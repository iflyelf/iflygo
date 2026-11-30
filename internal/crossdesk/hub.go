package crossdesk

import (
	"context"
	"crypto/ed25519"
	"crypto/rand"
	"encoding/hex"
	"encoding/json"
	"log"
	"net"
	"net/http"
	"strings"
	"sync"
	"sync/atomic"
	"time"

	"nhooyr.io/websocket"

	"github.com/iflyelf/iflygo/internal/pkg/audit"
)

// Hub 原生 CrossDesk 信令服务。
type Hub struct {
	store DeviceStore
	turn  TurnConfig
	log   *log.Logger
	// enabled 在请求时读取设置，支持页面开关而无需重启路由。
	enabled func() bool
	audit   *audit.Logger

	mu            sync.Mutex
	clients       map[string]*client
	transmissions map[string]*transmission
	attempts      map[string]*attemptWindow
	// passwordResults 记录 change_password 的 request_id -> 新密码，保证重试幂等。
	passwordResults map[string]string
	challenges      map[*client]*loginChallenge
	tickets         map[string]*sessionTicket

	// shared 非空时启用 Redis 跨副本信令（presence/投递/成员/票据）。
	shared atomic.Pointer[sharedStore]
	runMu  sync.RWMutex
	runCtx context.Context
}

type sessionTicket struct {
	transmissionID string
	host           string
	guest          string
	token          string
	hostReady      bool
	guestReady     bool
}

type loginChallenge struct {
	id        string
	publicKey string
	nonce     string
	expires   time.Time
}

type attemptWindow struct {
	start time.Time
	count int
}

type transmission struct {
	host   string
	guests map[string]bool
}

type client struct {
	hub    *Hub
	ws     *websocket.Conn
	remote string
	userID string
	// connID 区分同一用户的重连；旧连接的清理不能覆盖新连接的共享状态。
	connID string
	send   chan []byte
	done   chan struct{}
	once   sync.Once
}

func NewHub(store DeviceStore, turn TurnConfig, enabled func() bool, logger *log.Logger) *Hub {
	if logger == nil {
		logger = log.Default()
	}
	return &Hub{
		store: store, turn: turn, enabled: enabled, log: logger,
		clients: map[string]*client{}, transmissions: map[string]*transmission{},
		attempts: map[string]*attemptWindow{}, passwordResults: map[string]string{},
		challenges: map[*client]*loginChallenge{},
		tickets:    map[string]*sessionTicket{},
	}
}

// SetAudit 注入审计日志（可选）。
func (h *Hub) SetAudit(l *audit.Logger) { h.audit = l }

func (h *Hub) logSession(action, tx, host, guest string) {
	if h.audit == nil || tx == "" {
		return
	}
	h.audit.Log(context.Background(), audit.Event{
		Action: action, Username: "system", TenantID: 1,
		ResourceType: "crossdesk_session", ResourceID: tx, ResourceName: host,
		Success: true, Details: map[string]any{"host": host, "guest": guest},
	})
}

// ServeWS 处理 CrossDesk WSS 信令连接。
func (h *Hub) ServeWS(w http.ResponseWriter, r *http.Request) {
	if h.enabled != nil && !h.enabled() {
		http.NotFound(w, r)
		return
	}
	conn, err := websocket.Accept(w, r, &websocket.AcceptOptions{
		OriginPatterns:     []string{"*"},
		CompressionMode:    websocket.CompressionDisabled,
		InsecureSkipVerify: false,
	})
	if err != nil {
		return
	}
	conn.SetReadLimit(1 << 20)
	connID, err := newNonce()
	if err != nil {
		connID = "conn-" + time.Now().Format("20060102150405.000000000")
	}
	c := &client{
		hub: h, ws: conn, remote: remoteIP(r), connID: connID,
		send: make(chan []byte, 64), done: make(chan struct{}),
	}
	go c.writeLoop()
	c.readLoop()
}

func (c *client) readLoop() {
	defer c.close()
	for {
		typ, data, err := c.ws.Read(context.Background())
		if err != nil {
			return
		}
		if typ != websocket.MessageText {
			continue
		}
		var msg map[string]any
		if json.Unmarshal(data, &msg) != nil {
			continue
		}
		c.hub.dispatch(c, msg)
	}
}

func (c *client) writeLoop() {
	for {
		select {
		case <-c.done:
			return
		case data := <-c.send:
			ctx, cancel := context.WithTimeout(context.Background(), 5*time.Second)
			err := c.ws.Write(ctx, websocket.MessageText, data)
			cancel()
			if err != nil {
				c.close()
				return
			}
		}
	}
}

func (c *client) close() {
	c.once.Do(func() {
		close(c.done)
		c.hub.unregister(c)
		_ = c.ws.Close(websocket.StatusNormalClosure, "")
	})
}

func (c *client) sendJSON(v any) {
	b, err := json.Marshal(v)
	if err != nil {
		return
	}
	c.sendRaw(b)
}

func (c *client) sendRaw(b []byte) {
	select {
	case <-c.done:
		return
	default:
	}
	select {
	case c.send <- b:
	default:
		c.close()
	}
}

// unregister 清理连接、在线状态与传输关系。
func (h *Hub) unregister(c *client) {
	ctx := h.signalContext()
	h.mu.Lock()
	current := c.userID != "" && h.clients[c.userID] == c
	if !current {
		h.mu.Unlock()
		return
	}
	delete(h.clients, c.userID)

	hostGuests := make([]string, 0)
	guestHosts := make([]string, 0)
	if !isTemporaryID(c.userID) {
		if tr := h.transmissions[c.userID]; tr != nil {
			for g := range tr.guests {
				hostGuests = append(hostGuests, g)
			}
		}
		delete(h.transmissions, c.userID)
	}
	for tid, tr := range h.transmissions {
		if tr.guests[c.userID] {
			delete(tr.guests, c.userID)
			guestHosts = append(guestHosts, tid)
		}
	}
	for k, t := range h.tickets {
		if t.host == c.userID || t.guest == c.userID {
			delete(h.tickets, k)
		}
	}
	h.mu.Unlock()

	stillCurrent := true
	if s := h.shared.Load(); s != nil && s.available() {
		if instance, connID, ok := s.online(ctx, c.userID); ok &&
			(instance != s.instanceID || connID != c.connID) {
			// 用户已经重连到本副本的新连接或其它副本：旧连接不能再清理共享状态。
			stillCurrent = false
		}
	}
	if stillCurrent {
		if s := h.shared.Load(); s != nil && s.available() {
			s.setOffline(ctx, c.userID, c.connID)
			if !isTemporaryID(c.userID) {
				if guests, err := s.deleteHost(ctx, c.userID); err == nil {
					hostGuests = append(hostGuests, guests...)
				}
			}
			if hosts, err := s.guestHosts(ctx, c.userID); err == nil {
				guestHosts = append(guestHosts, hosts...)
			}
			for _, host := range guestHosts {
				_ = s.leave(ctx, host, c.userID)
			}
			s.deleteTicketsForUser(ctx, c.userID)
		}
	}

	if stillCurrent {
		for _, guest := range uniqueStrings(hostGuests) {
			h.sendTo(ctx, guest, map[string]any{
				"type": "user_leave_transmission", "transmission_id": c.userID, "user_id": c.userID,
			})
			h.logSession(audit.ActionCrossDeskSessionEnd, c.userID, c.userID, guest)
		}
		for _, host := range uniqueStrings(guestHosts) {
			h.sendTo(ctx, host, map[string]any{
				"type": "user_leave_transmission", "transmission_id": host, "user_id": c.userID,
			})
			h.logSession(audit.ActionCrossDeskSessionEnd, host, host, c.userID)
		}
		_ = h.store.MarkOnline(c.userID, false)
	}
}

func (h *Hub) dispatch(c *client, msg map[string]any) {
	typ, _ := msg["type"].(string)
	switch typ {
	case "ping":
		c.sendJSON(map[string]any{"type": "pong"})
	case "login":
		h.handleLogin(c, msg)
	case "join_transmission":
		h.handleJoin(c, msg)
	case "query_user_id_list":
		h.handleUserList(c, msg)
	case "offer":
		h.relay(c, msg, "offer")
	case "answer":
		h.relay(c, msg, "answer")
	case "new_candidate":
		h.relay(c, msg, "new_candidate")
	case "new_candidate_mid":
		h.relay(c, msg, "new_candidate_mid")
	case "user_leave_transmission":
		h.handleLeave(c, msg)
	case "turn_credentials":
		h.handleTurn(c)
	case "recent_connections_presence":
		h.handlePresence(c, msg)
	case "session_report":
		h.handleSessionReport(c, msg)
	case "client_info":
		// 客户端版本/平台仅用于统计，Phase 1 不持久化。
	case "disconnect_peer":
		h.handleDisconnectPeer(c, msg)
	case "revoke_reconnect_credential":
		h.handleRevokeReconnect(c)
	case "change_password":
		h.handleChangePassword(c, msg)
	default:
		// 未知类型保持兼容：忽略而不是断开连接。
	}
}

func (h *Hub) handleLogin(c *client, msg map[string]any) {
	if !h.allowAttempt(c.remote) {
		c.sendJSON(map[string]any{
			"type": "login", "user_id": "", "status": "fail", "reason": "Too many authentication attempts",
		})
		return
	}
	id, _ := msg["user_id"].(string)
	id = strings.TrimSpace(id)

	if dk, ok := msg["device_key"].(map[string]any); ok {
		h.handleKeyLogin(c, msg, dk)
		return
	}

	// 重连令牌优先：不依赖密码，令牌本身即凭据。
	if token, _ := msg["reconnect_token"].(string); token != "" {
		version, _ := msg["reconnect_version"].(float64)
		rawID := id
		if i := strings.Index(rawID, "@"); i >= 0 {
			rawID = rawID[:i]
		}
		if int(version) == 1 {
			if expires, ok := h.store.VerifyReconnect(rawID, token); ok {
				h.completeLogin(c, rawID, rawID, nil, true, expires)
				return
			}
			c.sendJSON(map[string]any{
				"type": "login", "user_id": "", "status": "fail",
				"reason": "Reconnect expired or invalid", "reconnect_rejected": true,
			})
			return
		}
	}

	dev, ret, _, ok := h.resolveLogin(id)
	if !ok {
		c.sendJSON(map[string]any{
			"type": "login", "user_id": "", "status": "fail", "reason": "Authentication failed",
		})
		return
	}
	if key, exists := h.store.LoginKey(dev.ID); exists && key != "" {
		c.sendJSON(map[string]any{
			"type": "login", "user_id": "", "status": "fail",
			"reason": "Device key authentication required", "error_code": "DEVICE_KEY_REQUIRED",
		})
		return
	}
	// 客户端请求重连令牌时，成功登录后签发（临时控制器不签发）。
	var reconnect map[string]any
	if v, _ := msg["reconnect_version"].(float64); int(v) == 1 && persistentDevice(dev.ID) {
		if token, expires, err := h.store.IssueReconnect(dev.ID); err == nil {
			reconnect = map[string]any{"reconnect_version": 1, "reconnect_token": token, "reconnect_expires_at": expires}
		}
	}
	h.completeLogin(c, dev.ID, ret, reconnect, false, 0)
}

func (h *Hub) completeLogin(c *client, id, ret string, extra map[string]any, reconnected bool, expires int64) {
	c.userID = id
	h.bind(c)
	_ = h.store.MarkOnline(id, true)
	resp := map[string]any{"type": "login", "user_id": ret, "status": "success"}
	if t := h.turn.turnFor(id); t != nil {
		resp["turn"] = t
	}
	if reconnected {
		resp["reconnected"] = true
		resp["reconnect_version"] = 1
		resp["reconnect_expires_at"] = expires
	}
	for k, v := range extra {
		resp[k] = v
	}
	c.sendJSON(resp)
}

func (h *Hub) handleKeyLogin(c *client, msg, dk map[string]any) {
	version, _ := dk["version"].(float64)
	if int(version) != 1 {
		h.keyLoginFail(c, "AUTHENTICATION_FAILED", "Authentication failed")
		return
	}
	publicKey, _ := dk["public_key"].(string)
	publicKey = strings.ToLower(strings.TrimSpace(publicKey))
	if !validHex(publicKey, 32) {
		h.keyLoginFail(c, "AUTHENTICATION_FAILED", "Authentication failed")
		return
	}
	identity, _ := msg["user_id"].(string)
	identity = strings.TrimSpace(identity)
	id, password := splitIDPassword(identity)
	controller := strings.HasPrefix(id, "C-")
	deviceID := id
	if controller {
		deviceID = strings.TrimPrefix(id, "C-")
	}
	if len(id) > 128 || strings.ContainsRune(identity, 0) || isTemporaryID(deviceID) || deviceID == "web" || deviceID == "cli" {
		h.keyLoginFail(c, "AUTHENTICATION_FAILED", "Authentication failed")
		return
	}

	signature, _ := dk["signature"].(string)
	if signature == "" {
		// 第一阶段：下发随机 nonce 挑战。
		if password != "" {
			h.keyLoginFail(c, "AUTHENTICATION_FAILED", "Authentication failed")
			return
		}
		if !h.allowAttempt(c.remote) {
			h.keyLoginFail(c, "CREDENTIAL_RATE_LIMITED", "Too many authentication attempts")
			return
		}
		nonce, err := newNonce()
		if err != nil {
			h.keyLoginFail(c, "AUTHENTICATION_FAILED", "Authentication failed")
			return
		}
		h.mu.Lock()
		h.challenges[c] = &loginChallenge{id: id, publicKey: publicKey, nonce: nonce, expires: time.Now().Add(10 * time.Second)}
		h.mu.Unlock()
		passwordRequired := id != "" && !controller
		if passwordRequired {
			if key, exists := h.store.LoginKey(deviceID); exists && key != "" {
				passwordRequired = false
			}
		}
		c.sendJSON(map[string]any{
			"type": "login_challenge", "user_id": id, "device_key_version": 1,
			"nonce": nonce, "password_required": passwordRequired,
		})
		return
	}

	nonce, _ := dk["nonce"].(string)
	h.mu.Lock()
	ch := h.challenges[c]
	delete(h.challenges, c)
	h.mu.Unlock()
	if ch == nil || time.Now().After(ch.expires) || ch.id != id || ch.publicKey != publicKey || ch.nonce == "" || ch.nonce != nonce {
		h.keyLoginFail(c, "AUTHENTICATION_FAILED", "Authentication failed")
		return
	}
	if !verifyDeviceSignature(id, publicKey, nonce, signature) {
		h.keyLoginFail(c, "AUTHENTICATION_FAILED", "Authentication failed")
		return
	}

	if id == "" {
		// 首次注册：生成设备 ID/密码，并绑定公钥。
		dev, pwd, err := h.store.Register("desktop")
		if err != nil {
			h.keyLoginFail(c, "AUTHENTICATION_FAILED", "Authentication failed")
			return
		}
		if err := h.store.BindLoginKey(dev.ID, publicKey); err != nil {
			h.keyLoginFail(c, "AUTHENTICATION_FAILED", "Authentication failed")
			return
		}
		h.completeKeyLogin(c, dev.ID, dev.ID+"@"+pwd)
		return
	}
	storedKey, exists := h.store.LoginKey(deviceID)
	if !exists {
		h.keyLoginFail(c, "AUTHENTICATION_FAILED", "Authentication failed")
		return
	}
	if storedKey != "" {
		if storedKey != publicKey || password != "" {
			h.keyLoginFail(c, "AUTHENTICATION_FAILED", "Authentication failed")
			return
		}
		h.completeKeyLogin(c, id, id)
		return
	}
	// 首次为已有设备绑定公钥：仍要求一次密码验证，且控制器不能绑定。
	if controller || password == "" {
		h.keyLoginFail(c, "AUTHENTICATION_FAILED", "Authentication failed")
		return
	}
	if _, ok := h.store.Verify(deviceID, password); !ok {
		h.keyLoginFail(c, "AUTHENTICATION_FAILED", "Authentication failed")
		return
	}
	if err := h.store.BindLoginKey(deviceID, publicKey); err != nil {
		h.keyLoginFail(c, "AUTHENTICATION_FAILED", "Authentication failed")
		return
	}
	h.completeKeyLogin(c, id, id)
}

func (h *Hub) completeKeyLogin(c *client, id, ret string) {
	c.userID = id
	h.bind(c)
	_ = h.store.MarkOnline(id, true)
	resp := map[string]any{
		"type": "login", "user_id": ret, "status": "success", "device_key_version": 1,
	}
	if t := h.turn.turnFor(id); t != nil {
		resp["turn"] = t
	}
	c.sendJSON(resp)
}

func (h *Hub) keyLoginFail(c *client, code, reason string) {
	c.sendJSON(map[string]any{
		"type": "login", "user_id": "", "status": "fail", "reason": reason, "error_code": code,
	})
}

func validHex(s string, bytes int) bool {
	if len(s) != bytes*2 {
		return false
	}
	_, err := hex.DecodeString(s)
	return err == nil
}

func newNonce() (string, error) {
	b := make([]byte, 32)
	if _, err := rand.Read(b); err != nil {
		return "", err
	}
	return hex.EncodeToString(b), nil
}

func verifyDeviceSignature(id, publicKey, nonce, signature string) bool {
	pub, err := hex.DecodeString(publicKey)
	if err != nil || len(pub) != ed25519.PublicKeySize {
		return false
	}
	sig, err := hex.DecodeString(signature)
	if err != nil || len(sig) != ed25519.SignatureSize {
		return false
	}
	transcript, _ := json.Marshal([]string{"crossdesk.device-login.v1", id, publicKey, nonce})
	return ed25519.Verify(ed25519.PublicKey(pub), transcript, sig)
}

func (h *Hub) resolveLogin(raw string) (Device, string, string, bool) {
	switch {
	case strings.HasPrefix(raw, "C-"):
		return Device{ID: raw, Kind: "controller"}, raw, "", true
	case raw == "web" || raw == "cli":
		dev, _, err := h.store.Register(raw)
		if err != nil {
			return Device{}, "", "", false
		}
		return dev, dev.ID, "", true
	case raw == "":
		dev, pwd, err := h.store.Register("desktop")
		if err != nil {
			return Device{}, "", "", false
		}
		return dev, dev.ID + "@" + pwd, pwd, true
	case strings.Contains(raw, "@"):
		parts := strings.SplitN(raw, "@", 2)
		dev, ok := h.store.Verify(parts[0], parts[1])
		if !ok {
			return Device{}, "", "", false
		}
		return dev, parts[0], parts[1], true
	case isTemporaryID(raw):
		return Device{ID: raw, Kind: "controller"}, raw, "", true
	default:
		dev, ok := h.store.Verify(raw, "")
		if !ok {
			return Device{}, "", "", false
		}
		return dev, raw, "", true
	}
}

func (h *Hub) bind(c *client) {
	ctx := h.signalContext()
	h.mu.Lock()
	old := h.clients[c.userID]
	h.clients[c.userID] = c
	if !isTemporaryID(c.userID) {
		h.transmissions[c.userID] = &transmission{host: c.userID, guests: map[string]bool{}}
	}
	h.mu.Unlock()

	// 先写新连接的 presence，再关闭旧连接：旧连接 unregister 时会看到
	// presence 已属于新连接，从而跳过共享状态清理，避免误删新会话。
	if s := h.shared.Load(); s != nil && s.available() {
		oldInstance, _, hadOld := s.online(ctx, c.userID)
		if !isTemporaryID(c.userID) {
			_ = s.ensureHost(ctx, c.userID)
		}
		_ = s.setOnline(ctx, c.userID, c.connID)
		if hadOld && oldInstance != s.instanceID {
			_ = s.kickInstance(ctx, oldInstance, c.userID)
		}
	}
	if old != nil && old != c {
		go old.close()
	}
}

func (h *Hub) handleJoin(c *client, msg map[string]any) {
	if c.userID == "" {
		c.sendJSON(map[string]any{"type": "user_join_transmission", "status": "failed", "reason": "Not authenticated"})
		return
	}
	tidRaw, _ := msg["transmission_id"].(string)
	target, pwd := splitIDPassword(tidRaw)
	if target == "" {
		c.sendJSON(map[string]any{"type": "user_join_transmission", "status": "failed", "reason": "Invalid transmission"})
		return
	}
	ticket, _ := msg["join_ticket"].(string)
	if strings.TrimSpace(ticket) != "" {
		if !h.store.ConsumeJoinTicket(target, strings.TrimSpace(ticket), c.remote) {
			c.sendJSON(map[string]any{
				"type": "user_join_transmission", "transmission_id": target,
				"status": "failed", "error_code": "JOIN_TICKET_INVALID", "reason": "Join ticket invalid or expired",
			})
			return
		}
	} else {
		if pwd == "" {
			c.sendJSON(map[string]any{
				"type": "user_join_transmission", "transmission_id": target,
				"status": "failed", "error_code": "PASSWORD_REQUIRED", "reason": "Password required",
			})
			return
		}
		if _, ok := h.store.Verify(target, pwd); !ok {
			c.sendJSON(map[string]any{
				"type": "user_join_transmission", "transmission_id": target,
				"status": "failed", "error_code": "AUTHENTICATION_FAILED", "reason": "Authentication failed",
			})
			return
		}
	}

	ctx := h.signalContext()
	if isTemporaryID(target) || !h.online(ctx, target) || !h.isActiveHost(ctx, target) {
		c.sendJSON(map[string]any{
			"type": "user_join_transmission", "transmission_id": target,
			"status": "failed", "error_code": "REMOTE_UNAVAILABLE", "reason": "Remote unavailable",
		})
		return
	}
	if err := h.joinTx(ctx, target, c.userID); err != nil {
		c.sendJSON(map[string]any{
			"type": "user_join_transmission", "transmission_id": target,
			"status": "failed", "error_code": "REMOTE_UNAVAILABLE", "reason": "Remote unavailable",
		})
		return
	}
	if !h.sendTo(ctx, target, map[string]any{
		"type": "user_join_transmission", "transmission_id": target,
		"user_id": c.userID, "status": "success",
	}) {
		h.leaveTx(ctx, target, c.userID)
		c.sendJSON(map[string]any{
			"type": "user_join_transmission", "transmission_id": target,
			"status": "failed", "error_code": "REMOTE_UNAVAILABLE", "reason": "Remote unavailable",
		})
		return
	}
	h.issueSessionTicket(ctx, target, c.userID)
	h.logSession(audit.ActionCrossDeskSessionStart, target, target, c.userID)
}

func (h *Hub) handleUserList(c *client, msg map[string]any) {
	tidRaw, _ := msg["transmission_id"].(string)
	target, pwd := splitIDPassword(tidRaw)
	if target == "" || pwd == "" {
		c.sendJSON(map[string]any{"type": "user_id_list", "transmission_id": target, "user_id_list": []string{}, "status": "failed"})
		return
	}
	if _, ok := h.store.Verify(target, pwd); !ok {
		c.sendJSON(map[string]any{"type": "user_id_list", "transmission_id": target, "user_id_list": []string{}, "status": "failed"})
		return
	}
	ctx := h.signalContext()
	guests := h.guests(ctx, target)
	online := h.onlineMany(ctx, guests)
	list := []string{target}
	for _, guest := range guests {
		if online[guest] {
			list = append(list, guest)
		}
	}
	c.sendJSON(map[string]any{"type": "user_id_list", "transmission_id": target, "user_id_list": list, "status": "success"})
}

func (h *Hub) relay(c *client, msg map[string]any, kind string) {
	if c.userID == "" {
		return
	}
	tid, _ := msg["transmission_id"].(string)
	userID, _ := msg["user_id"].(string)
	remote, _ := msg["remote_user_id"].(string)
	if userID != "" && userID != c.userID {
		return
	}
	ctx := h.signalContext()
	if !h.authorized(ctx, tid, c.userID) || !h.authorized(ctx, tid, remote) {
		return
	}
	out := map[string]any{"type": kind, "transmission_id": tid, "remote_user_id": c.userID}
	switch kind {
	case "offer", "answer":
		sdp, _ := msg["sdp"].(string)
		if sdp == "" {
			return
		}
		out["sdp"] = sdp
		if kind == "offer" {
			if t := h.turn.turnFor(remote); t != nil {
				out["turn"] = t
			}
		}
	case "new_candidate_mid":
		candidate, _ := msg["candidate"].(string)
		mid, _ := msg["mid"].(string)
		if candidate == "" {
			return
		}
		out["candidate"], out["mid"] = candidate, mid
	case "new_candidate":
		candidate, _ := msg["candidate"].(string)
		if candidate == "" {
			candidate, _ = msg["sdp"].(string)
		}
		if candidate == "" {
			return
		}
		out["sdp"] = candidate
	}
	for _, k := range []string{"username_fragment", "ice_ufrag"} {
		if v, ok := msg[k].(string); ok && v != "" {
			out[k] = v
		}
	}
	h.sendTo(ctx, remote, out)
}

func (h *Hub) handleLeave(c *client, msg map[string]any) {
	tid, _ := msg["transmission_id"].(string)
	userID, _ := msg["user_id"].(string)
	if userID == "" || userID != c.userID {
		return
	}
	ctx := h.signalContext()
	if tid == c.userID {
		// host 离开：通知所有 guest 并释放传输。
		for _, guest := range h.deleteHostTx(ctx, tid) {
			h.deleteTicket(ctx, tid, guest)
			h.sendTo(ctx, guest, map[string]any{
				"type": "user_leave_transmission", "transmission_id": tid, "user_id": c.userID,
			})
			h.logSession(audit.ActionCrossDeskSessionEnd, tid, c.userID, guest)
		}
		return
	}
	if !h.isGuest(ctx, tid, c.userID) {
		return
	}
	h.leaveTx(ctx, tid, c.userID)
	h.deleteTicket(ctx, tid, c.userID)
	h.logSession(audit.ActionCrossDeskSessionEnd, tid, tid, c.userID)
	h.sendTo(ctx, tid, map[string]any{
		"type": "user_leave_transmission", "transmission_id": tid, "user_id": c.userID,
	})
}

func (h *Hub) handleDisconnectPeer(c *client, msg map[string]any) {
	tid, _ := msg["transmission_id"].(string)
	remote, _ := msg["remote_user_id"].(string)
	ctx := h.signalContext()
	if tid != c.userID || !h.isGuest(ctx, tid, remote) {
		return
	}
	h.leaveTx(ctx, tid, remote)
	h.deleteTicket(ctx, tid, remote)
	h.logSession(audit.ActionCrossDeskSessionEnd, tid, c.userID, remote)
	h.sendTo(ctx, remote, map[string]any{
		"type": "user_leave_transmission", "transmission_id": tid, "user_id": c.userID,
	})
}

func (h *Hub) handleRevokeReconnect(c *client) {
	if c.userID == "" {
		c.sendJSON(map[string]any{"type": "revoke_reconnect_credential", "user_id": "", "status": "fail"})
		return
	}
	if err := h.store.RevokeReconnect(c.userID); err != nil {
		c.sendJSON(map[string]any{"type": "revoke_reconnect_credential", "user_id": c.userID, "status": "fail", "reason": "Unable to revoke reconnect credential"})
		return
	}
	c.sendJSON(map[string]any{"type": "revoke_reconnect_credential", "user_id": c.userID, "status": "success"})
}

func (h *Hub) handleChangePassword(c *client, msg map[string]any) {
	requestID, _ := msg["request_id"].(string)
	newPassword, _ := msg["new_password"].(string)
	out := map[string]any{"type": "change_password", "user_id": c.userID, "request_id": requestID}
	if strings.TrimSpace(requestID) == "" || len(requestID) > 128 || strings.ContainsRune(requestID, 0) {
		out["status"] = "fail"
		out["reason"] = "Missing or invalid request ID"
		c.sendJSON(out)
		return
	}
	if c.userID == "" {
		out["status"] = "fail"
		out["reason"] = "Not authenticated"
		c.sendJSON(out)
		return
	}
	if isTemporaryID(c.userID) || strings.HasPrefix(c.userID, "C-") {
		out["status"] = "fail"
		out["reason"] = "Password changes are not allowed for this identity"
		c.sendJSON(out)
		return
	}
	if len(newPassword) != 6 {
		out["status"] = "fail"
		out["reason"] = "Password must contain exactly 6 characters"
		c.sendJSON(out)
		return
	}
	key := c.userID + "\n" + requestID
	h.mu.Lock()
	prev, exists := h.passwordResults[key]
	if len(h.passwordResults) > 4096 && !exists {
		for k := range h.passwordResults {
			delete(h.passwordResults, k)
			break
		}
	}
	h.mu.Unlock()
	if exists {
		if prev == newPassword {
			out["status"] = "success"
		} else {
			out["status"] = "fail"
			out["reason"] = "Request ID was already used"
		}
		c.sendJSON(out)
		return
	}
	if err := h.store.ChangePassword(c.userID, newPassword); err != nil {
		out["status"] = "fail"
		out["reason"] = "Failed to update password"
		c.sendJSON(out)
		return
	}
	_ = h.store.RevokeReconnect(c.userID)
	h.mu.Lock()
	h.passwordResults[key] = newPassword
	h.mu.Unlock()
	out["status"] = "success"
	c.sendJSON(out)
}

func (h *Hub) handleTurn(c *client) {
	if c.userID == "" {
		c.sendJSON(map[string]any{"type": "turn_credentials", "status": "fail", "reason": "Not authenticated"})
		return
	}
	t := h.turn.turnFor(c.userID)
	if t == nil {
		c.sendJSON(map[string]any{"type": "turn_credentials", "status": "fail", "reason": "TURN credentials are not configured"})
		return
	}
	c.sendJSON(map[string]any{"type": "turn_credentials", "status": "success", "turn": t})
}

func (h *Hub) handlePresence(c *client, msg map[string]any) {
	ids, _ := msg["devices"].([]any)
	resp := map[string]any{"type": "presence", "devices": []any{}}
	list := make([]any, 0, len(ids))
	lookup := make([]string, 0, len(ids))
	for _, v := range ids {
		id, _ := v.(string)
		if id != "" {
			lookup = append(lookup, id)
		}
	}
	online := h.onlineMany(h.signalContext(), lookup)
	for _, v := range ids {
		id, _ := v.(string)
		if id == "" {
			continue
		}
		list = append(list, map[string]any{"id": id, "online": online[id]})
	}
	resp["devices"] = list
	c.sendJSON(resp)
}

func remoteIP(r *http.Request) string {
	if r == nil {
		return "unknown"
	}
	// 反向代理场景优先使用真实客户端 IP；生产环境应由代理覆盖这些头。
	for _, h := range []string{"X-Real-IP", "X-Forwarded-For"} {
		v := strings.TrimSpace(r.Header.Get(h))
		if v == "" {
			continue
		}
		if i := strings.Index(v, ","); i >= 0 {
			v = strings.TrimSpace(v[:i])
		}
		if net.ParseIP(v) != nil {
			return v
		}
	}
	host, _, err := net.SplitHostPort(strings.TrimSpace(r.RemoteAddr))
	if err == nil && host != "" {
		return host
	}
	return r.RemoteAddr
}

// allowAttempt 每个来源每分钟最多 60 次登录/注册尝试，避免设备 ID 暴力枚举与批量注册。
func (h *Hub) allowAttempt(ip string) bool {
	now := time.Now()
	h.mu.Lock()
	defer h.mu.Unlock()
	if len(h.attempts) > 20000 {
		for k, v := range h.attempts {
			if now.Sub(v.start) > 2*time.Minute {
				delete(h.attempts, k)
			}
		}
	}
	w := h.attempts[ip]
	if w == nil || now.Sub(w.start) > time.Minute {
		h.attempts[ip] = &attemptWindow{start: now, count: 1}
		return true
	}
	if w.count >= 60 {
		return false
	}
	w.count++
	return true
}

func splitIDPassword(raw string) (string, string) {
	raw = strings.TrimSpace(raw)
	if i := strings.Index(raw, "@"); i >= 0 {
		return raw[:i], raw[i+1:]
	}
	return raw, ""
}

func (h *Hub) issueSessionTicket(ctx context.Context, tx, guest string) {
	token, err := newNonce()
	if err != nil {
		return
	}
	t := sessionTicket{transmissionID: tx, host: tx, guest: guest, token: token}
	h.putTicket(ctx, t)
	msg := map[string]any{
		"type": "session_ticket", "transmission_id": tx,
		"host_id": tx, "guest_id": guest, "token": token,
	}
	h.sendTo(ctx, tx, msg)
	h.sendTo(ctx, guest, msg)
}

func (h *Hub) handleSessionReport(c *client, msg map[string]any) {
	tx, _ := msg["transmission_id"].(string)
	guest, _ := msg["guest_id"].(string)
	token, _ := msg["token"].(string)
	alive, _ := msg["alive"].(bool)
	if tx == "" || guest == "" || token == "" {
		return
	}
	ctx := h.signalContext()
	t, ok := h.getTicket(ctx, tx, guest)
	if !ok || t.token != token || (c.userID != t.host && c.userID != t.guest) {
		return
	}
	if !alive {
		h.deleteTicket(ctx, tx, guest)
		h.leaveTx(ctx, tx, guest)
		h.logSession(audit.ActionCrossDeskSessionEnd, tx, t.host, guest)
		h.sendTo(ctx, t.host, map[string]any{
			"type": "user_leave_transmission", "transmission_id": tx, "user_id": guest,
		})
		h.sendTo(ctx, t.guest, map[string]any{
			"type": "user_leave_transmission", "transmission_id": tx, "user_id": t.host,
		})
		return
	}
	if h.setTicketReady(ctx, tx, guest, c.userID) {
		ack := map[string]any{"type": "session_resumed", "transmission_id": tx, "guest_id": guest}
		h.sendTo(ctx, t.host, ack)
		h.sendTo(ctx, t.guest, ack)
	}
}

// ServeStats 原生 CrossDesk 统计接口。
func (h *Hub) ServeStats(w http.ResponseWriter, r *http.Request) {
	if h.enabled != nil && !h.enabled() {
		http.NotFound(w, r)
		return
	}
	w.Header().Set("Content-Type", "application/json; charset=utf-8")
	w.Header().Set("Cache-Control", "no-store")
	_ = json.NewEncoder(w).Encode(h.Stats())
}

// Stats 返回设备与连接统计（供原生 /crossdesk/stats 使用）。
func (h *Hub) Stats() map[string]any {
	total, online, err := h.store.Stats()
	if err != nil {
		total, online = 0, 0
	}
	h.mu.Lock()
	conns := len(h.clients)
	h.mu.Unlock()
	return map[string]any{
		"devices": total, "online_devices": online,
		"connections": conns, "transmissions": h.txCount(h.signalContext()),
		"time": time.Now().UTC().Format(time.RFC3339),
	}
}

// SessionView 原生信令活动会话视图。
type SessionView struct {
	TransmissionID string   `json:"transmission_id"`
	Host           string   `json:"host"`
	Guests         []string `json:"guests"`
}

// Sessions 返回活动传输与 guest 列表（Redis 可用时为全局视图）。
func (h *Hub) Sessions() []SessionView {
	return h.sessions(h.signalContext())
}

// Kick 断开指定用户连接；host 断开时会由 unregister 通知其 guests。
func (h *Hub) Kick(id string) bool {
	if h.kickLocal(id) {
		return true
	}
	if s := h.shared.Load(); s != nil && s.available() {
		return s.kick(h.signalContext(), id)
	}
	return false
}

// DisconnectGuest 由 host 或管理员断开指定 guest。
func (h *Hub) DisconnectGuest(transmissionID, guest string) bool {
	ctx := h.signalContext()
	if !h.isGuest(ctx, transmissionID, guest) {
		return false
	}
	h.leaveTx(ctx, transmissionID, guest)
	h.deleteTicket(ctx, transmissionID, guest)
	h.logSession(audit.ActionCrossDeskSessionEnd, transmissionID, transmissionID, guest)
	h.sendTo(ctx, guest, map[string]any{
		"type": "user_leave_transmission", "transmission_id": transmissionID, "user_id": transmissionID,
	})
	h.sendTo(ctx, transmissionID, map[string]any{
		"type": "user_leave_transmission", "transmission_id": transmissionID, "user_id": guest,
	})
	return true
}
