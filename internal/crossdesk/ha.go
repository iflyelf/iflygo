package crossdesk

import (
	"context"
	"encoding/json"
	"sort"
	"time"

	"github.com/iflyelf/iflygo/internal/pkg/cache"
)

// SetCache 注入 Redis 缓存；Redis 可用时启用跨副本信令。
func (h *Hub) SetCache(c *cache.Cache) {
	h.ReloadShared(c)
}

// Start 启动跨副本订阅与在线心跳。
func (h *Hub) Start(ctx context.Context) {
	h.runMu.Lock()
	h.runCtx = ctx
	h.runMu.Unlock()
	if s := h.shared.Load(); s != nil {
		s.start(ctx)
		h.log.Printf("✅ CrossDesk 跨副本信令已启用（Redis Pub/Sub, instance=%s）", s.instanceID)
	}
	go h.presenceLoop(ctx)
}

// Close 停止跨副本订阅，并尽量清除本实例的 presence，避免其它副本
// 在 TTL 内继续把消息路由到已退出的进程。
func (h *Hub) Close() {
	h.runMu.Lock()
	h.runCtx = nil
	h.runMu.Unlock()
	s := h.shared.Swap(nil)
	if s == nil {
		return
	}
	ctx, cancel := context.WithTimeout(context.Background(), 2*time.Second)
	h.mu.Lock()
	clients := make(map[string]string, len(h.clients))
	for id, c := range h.clients {
		if id != "" && c != nil && c.connID != "" {
			clients[id] = c.connID
		}
	}
	h.mu.Unlock()
	for id, connID := range clients {
		s.setOffline(ctx, id, connID)
	}
	cancel()
	s.close()
}

// ReloadShared 在 Redis 设置热更新后重建订阅（旧客户端会被关闭）。
func (h *Hub) ReloadShared(c *cache.Cache) {
	if old := h.shared.Swap(nil); old != nil {
		old.close()
	}
	if c == nil || !c.Enabled() {
		return
	}
	s := newSharedStore(c, h)
	h.shared.Store(s)
	if ctx := h.runContext(); ctx != nil {
		s.start(ctx)
		go h.refreshPresence(ctx)
		h.log.Printf("✅ CrossDesk 跨副本信令已重新连接（instance=%s）", s.instanceID)
	}
}

// WaitSharedReady 等待 Redis 订阅建立；仅用于测试/启动自检。
func (h *Hub) WaitSharedReady(ctx context.Context) bool {
	s := h.shared.Load()
	if s == nil {
		return false
	}
	return s.waitReady(ctx)
}

func (h *Hub) runContext() context.Context {
	h.runMu.RLock()
	defer h.runMu.RUnlock()
	return h.runCtx
}

func (h *Hub) signalContext() context.Context {
	if ctx := h.runContext(); ctx != nil {
		return ctx
	}
	return context.Background()
}

func (h *Hub) presenceLoop(ctx context.Context) {
	ticker := time.NewTicker(30 * time.Second)
	defer ticker.Stop()
	for {
		h.refreshPresence(ctx)
		select {
		case <-ctx.Done():
			return
		case <-ticker.C:
		}
	}
}

func (h *Hub) refreshPresence(ctx context.Context) {
	s := h.shared.Load()
	if s == nil || !s.available() {
		return
	}
	h.mu.Lock()
	clients := make(map[string]string, len(h.clients))
	activeHosts := make([]string, 0, len(h.clients))
	for id, c := range h.clients {
		if id != "" && c != nil && c.connID != "" {
			clients[id] = c.connID
			if !isTemporaryID(id) && h.transmissions[id] != nil {
				activeHosts = append(activeHosts, id)
			}
		}
	}
	h.mu.Unlock()
	s.setOnlineMany(ctx, clients, activeHosts)
}

func (h *Hub) localClient(id string) *client {
	h.mu.Lock()
	defer h.mu.Unlock()
	return h.clients[id]
}

func (h *Hub) deliverLocal(id string, data []byte) bool {
	c := h.localClient(id)
	if c == nil {
		return false
	}
	c.sendRaw(data)
	return true
}

func (h *Hub) kickLocal(id string) bool {
	c := h.localClient(id)
	if c == nil {
		return false
	}
	c.close()
	return true
}

func (h *Hub) sendTo(ctx context.Context, id string, msg map[string]any) bool {
	b, err := json.Marshal(msg)
	if err != nil {
		return false
	}
	if h.deliverLocal(id, b) {
		return true
	}
	if s := h.shared.Load(); s != nil && s.available() {
		return s.deliver(ctx, id, b)
	}
	return false
}

func (h *Hub) online(ctx context.Context, id string) bool {
	if id == "" {
		return false
	}
	if h.localClient(id) != nil {
		return true
	}
	if s := h.shared.Load(); s != nil && s.available() {
		_, _, ok := s.online(ctx, id)
		return ok
	}
	return false
}

func (h *Hub) onlineMany(ctx context.Context, ids []string) map[string]bool {
	out := make(map[string]bool, len(ids))
	missing := make([]string, 0, len(ids))
	for _, id := range ids {
		if id == "" {
			continue
		}
		if h.localClient(id) != nil {
			out[id] = true
		} else {
			missing = append(missing, id)
		}
	}
	if len(missing) == 0 {
		return out
	}
	if s := h.shared.Load(); s != nil && s.available() {
		if online, err := s.onlineMany(ctx, missing); err == nil {
			for id, ok := range online {
				if ok {
					out[id] = true
				}
			}
		}
	}
	return out
}

func (h *Hub) joinTx(ctx context.Context, host, guest string) error {
	h.mu.Lock()
	tr := h.transmissions[host]
	if tr == nil {
		tr = &transmission{host: host, guests: map[string]bool{}}
		h.transmissions[host] = tr
	}
	tr.guests[guest] = true
	h.mu.Unlock()
	if s := h.shared.Load(); s != nil && s.available() {
		return s.join(ctx, host, guest)
	}
	return nil
}

func (h *Hub) leaveTx(ctx context.Context, host, guest string) {
	h.mu.Lock()
	if tr := h.transmissions[host]; tr != nil {
		delete(tr.guests, guest)
	}
	h.mu.Unlock()
	if s := h.shared.Load(); s != nil && s.available() {
		_ = s.leave(ctx, host, guest)
	}
}

func (h *Hub) deleteHostTx(ctx context.Context, host string) []string {
	h.mu.Lock()
	guests := make([]string, 0)
	if tr := h.transmissions[host]; tr != nil {
		for g := range tr.guests {
			guests = append(guests, g)
		}
	}
	delete(h.transmissions, host)
	h.mu.Unlock()
	if s := h.shared.Load(); s != nil && s.available() {
		if remote, err := s.deleteHost(ctx, host); err == nil {
			guests = append(guests, remote...)
		}
	}
	return uniqueStrings(guests)
}

func (h *Hub) guests(ctx context.Context, host string) []string {
	if s := h.shared.Load(); s != nil && s.available() {
		if guests, err := s.guests(ctx, host); err == nil {
			return guests
		}
	}
	h.mu.Lock()
	defer h.mu.Unlock()
	tr := h.transmissions[host]
	if tr == nil {
		return nil
	}
	out := make([]string, 0, len(tr.guests))
	for g := range tr.guests {
		out = append(out, g)
	}
	sort.Strings(out)
	return out
}

// isActiveHost 判断 host 是否处于可接单状态（已登录且未主动结束传输）。
func (h *Hub) isActiveHost(ctx context.Context, host string) bool {
	// 本副本上的 host 以本地连接为准：Redis 短暂不可用时仍能本地接单。
	h.mu.Lock()
	localActive := h.clients[host] != nil && h.transmissions[host] != nil
	h.mu.Unlock()
	if localActive {
		return true
	}
	if s := h.shared.Load(); s != nil && s.available() {
		if ok, err := s.isActiveHost(ctx, host); err == nil {
			return ok
		}
	}
	return false
}

func (h *Hub) isGuest(ctx context.Context, host, guest string) bool {
	if host == "" || guest == "" {
		return false
	}
	if s := h.shared.Load(); s != nil && s.available() {
		if ok, err := s.isGuest(ctx, host, guest); err == nil {
			return ok
		}
	}
	h.mu.Lock()
	defer h.mu.Unlock()
	return h.transmissions[host] != nil && h.transmissions[host].guests[guest]
}

func (h *Hub) authorized(ctx context.Context, tx, id string) bool {
	if tx == "" || id == "" {
		return false
	}
	if tx == id {
		return true
	}
	return h.isGuest(ctx, tx, id)
}

func (h *Hub) putTicket(ctx context.Context, t sessionTicket) {
	if s := h.shared.Load(); s != nil && s.available() {
		if err := s.putTicket(ctx, t); err == nil {
			return
		}
	}
	h.mu.Lock()
	h.tickets[t.transmissionID+"\n"+t.guest] = &t
	h.mu.Unlock()
}

func (h *Hub) getTicket(ctx context.Context, host, guest string) (*sessionTicket, bool) {
	if s := h.shared.Load(); s != nil && s.available() {
		if t, ok := s.getTicket(ctx, host, guest); ok {
			return t, true
		}
	}
	h.mu.Lock()
	defer h.mu.Unlock()
	t := h.tickets[host+"\n"+guest]
	if t == nil {
		return nil, false
	}
	cp := *t
	return &cp, true
}

func (h *Hub) setTicketReady(ctx context.Context, host, guest, userID string) bool {
	if s := h.shared.Load(); s != nil && s.available() {
		return s.setTicketReady(ctx, host, guest, userID)
	}
	h.mu.Lock()
	defer h.mu.Unlock()
	t := h.tickets[host+"\n"+guest]
	if t == nil {
		return false
	}
	if userID == t.host {
		t.hostReady = true
	} else {
		t.guestReady = true
	}
	return t.hostReady && t.guestReady
}

func (h *Hub) deleteTicket(ctx context.Context, host, guest string) {
	if s := h.shared.Load(); s != nil && s.available() {
		s.deleteTicket(ctx, host, guest)
	}
	h.mu.Lock()
	delete(h.tickets, host+"\n"+guest)
	h.mu.Unlock()
}

func (h *Hub) deleteTicketsForUser(ctx context.Context, userID string) {
	if s := h.shared.Load(); s != nil && s.available() {
		s.deleteTicketsForUser(ctx, userID)
	}
	h.mu.Lock()
	for k, t := range h.tickets {
		if t.host == userID || t.guest == userID {
			delete(h.tickets, k)
		}
	}
	h.mu.Unlock()
}

func (h *Hub) sessions(ctx context.Context) []SessionView {
	if s := h.shared.Load(); s != nil && s.available() {
		if out, err := s.sessions(ctx); err == nil {
			return out
		}
	}
	h.mu.Lock()
	defer h.mu.Unlock()
	out := make([]SessionView, 0, len(h.transmissions))
	for tid, tr := range h.transmissions {
		guests := make([]string, 0, len(tr.guests))
		for g := range tr.guests {
			guests = append(guests, g)
		}
		sort.Strings(guests)
		out = append(out, SessionView{TransmissionID: tid, Host: tr.host, Guests: guests})
	}
	sort.Slice(out, func(i, j int) bool { return out[i].TransmissionID < out[j].TransmissionID })
	return out
}

func (h *Hub) txCount(ctx context.Context) int {
	if s := h.shared.Load(); s != nil && s.available() {
		if n, err := s.activeCount(ctx); err == nil {
			return n
		}
	}
	h.mu.Lock()
	defer h.mu.Unlock()
	return len(h.transmissions)
}

func uniqueStrings(in []string) []string {
	if len(in) == 0 {
		return nil
	}
	seen := make(map[string]bool, len(in))
	out := make([]string, 0, len(in))
	for _, v := range in {
		if v == "" || seen[v] {
			continue
		}
		seen[v] = true
		out = append(out, v)
	}
	sort.Strings(out)
	return out
}
