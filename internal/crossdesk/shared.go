package crossdesk

import (
	"context"
	"encoding/json"
	"sort"
	"strconv"
	"sync"
	"time"

	"github.com/redis/go-redis/v9"

	"github.com/iflyelf/iflygo/internal/pkg/cache"
)

// 跨副本信令状态（Redis 可用时启用）：
//
//   - presence：user_id -> instance_id|conn_id，带 TTL，用于把消息路由到
//     用户实际连接的副本；
//   - transmission：host 的 guest 集合、guest 加入的 transmission 集合；
//   - ticket：session_ticket 的共享副本，支持跨副本恢复会话；
//   - deliver:<instance>：每个副本订阅自己的投递频道，消息只发给目标副本。
//
// Redis 不可用时 Hub 会退回进程内 map，保持单机行为不变。
const (
	sharedPresenceTTL = 90 * time.Second
	sharedSessionTTL  = 24 * time.Hour
	sharedTicketTTL   = time.Hour
)

type sharedStore struct {
	cache      *cache.Cache
	hub        *Hub
	instanceID string

	mu        sync.Mutex
	ctx       context.Context
	cancel    context.CancelFunc
	ps        *redis.PubSub
	ready     chan struct{}
	readyOnce sync.Once
}

type busEnvelope struct {
	Target string          `json:"target"`
	Kind   string          `json:"kind,omitempty"`
	Data   json.RawMessage `json:"data,omitempty"`
}

func newSharedStore(c *cache.Cache, hub *Hub) *sharedStore {
	instanceID, err := newNonce()
	if err != nil {
		instanceID = "instance-" + strconv.FormatInt(time.Now().UnixNano(), 36)
	}
	return &sharedStore{cache: c, hub: hub, instanceID: instanceID, ready: make(chan struct{})}
}

func (s *sharedStore) available() bool {
	return s != nil && s.cache != nil && s.cache.Enabled() && s.cache.Client() != nil
}

func (s *sharedStore) client() redis.UniversalClient {
	if s == nil || s.cache == nil {
		return nil
	}
	return s.cache.Client()
}

func (s *sharedStore) key(parts ...string) string {
	all := make([]string, 0, len(parts)+1)
	all = append(all, "crossdesk")
	all = append(all, parts...)
	return s.cache.Key(all...)
}

func (s *sharedStore) channel(instance string) string {
	return s.key("deliver", instance)
}

func (s *sharedStore) start(ctx context.Context) {
	if s == nil {
		return
	}
	s.mu.Lock()
	if s.ctx != nil {
		s.mu.Unlock()
		return
	}
	s.ctx, s.cancel = context.WithCancel(ctx)
	s.mu.Unlock()
	go s.subscribeLoop()
}

func (s *sharedStore) waitReady(ctx context.Context) bool {
	if s == nil {
		return false
	}
	select {
	case <-s.ready:
		return true
	case <-ctx.Done():
		return false
	}
}

func (s *sharedStore) close() {
	if s == nil {
		return
	}
	s.mu.Lock()
	cancel := s.cancel
	s.cancel = nil
	s.ps = nil
	s.mu.Unlock()
	if cancel != nil {
		cancel()
	}
	// 订阅连接由 subscribeLoop 统一关闭，避免与 Channel() 的读协程竞争。
}

func (s *sharedStore) runCtx() context.Context {
	s.mu.Lock()
	defer s.mu.Unlock()
	if s.ctx != nil {
		return s.ctx
	}
	return context.Background()
}

func (s *sharedStore) subscribeLoop() {
	ctx := s.runCtx()
	for {
		if ctx.Err() != nil {
			return
		}
		client := s.client()
		if client == nil {
			s.sleep(ctx, 2*time.Second)
			continue
		}
		ps := client.Subscribe(ctx, s.channel(s.instanceID))
		s.mu.Lock()
		s.ps = ps
		s.mu.Unlock()

		// Ping 会排在 SUBSCRIBE 之后执行，确认订阅已建立后再进入接收循环，
		// 避免启动瞬间的跨副本消息丢失。
		pingCtx, pingCancel := context.WithTimeout(ctx, 3*time.Second)
		err := ps.Ping(pingCtx, "ready")
		pingCancel()
		if err != nil {
			_ = ps.Close()
			s.mu.Lock()
			if s.ps == ps {
				s.ps = nil
			}
			s.mu.Unlock()
			s.sleep(ctx, 2*time.Second)
			continue
		}
		s.readyOnce.Do(func() { close(s.ready) })

		ch := ps.Channel(redis.WithChannelSize(128))
		reconnect := false
		for !reconnect {
			select {
			case <-ctx.Done():
				_ = ps.Close()
				return
			case msg, ok := <-ch:
				if !ok {
					reconnect = true
					break
				}
				s.handleMessage([]byte(msg.Payload))
			}
		}
		_ = ps.Close()
		s.mu.Lock()
		if s.ps == ps {
			s.ps = nil
		}
		s.mu.Unlock()
		s.sleep(ctx, 2*time.Second)
	}
}

func (s *sharedStore) sleep(ctx context.Context, d time.Duration) {
	timer := time.NewTimer(d)
	defer timer.Stop()
	select {
	case <-ctx.Done():
	case <-timer.C:
	}
}

func (s *sharedStore) handleMessage(payload []byte) {
	var env busEnvelope
	if json.Unmarshal(payload, &env) != nil || env.Target == "" {
		return
	}
	if env.Kind == "kick" {
		s.hub.kickLocal(env.Target)
		return
	}
	s.hub.deliverLocal(env.Target, []byte(env.Data))
}

func (s *sharedStore) publish(ctx context.Context, instance string, env busEnvelope) bool {
	client := s.client()
	if client == nil {
		return false
	}
	data, err := json.Marshal(env)
	if err != nil {
		return false
	}
	if err := client.Publish(ctx, s.channel(instance), data).Err(); err != nil {
		return false
	}
	return true
}

func (s *sharedStore) setOnline(ctx context.Context, userID, connID string) error {
	client := s.client()
	if client == nil {
		return nil
	}
	return client.Set(ctx, s.key("online", userID), s.instanceID+"|"+connID, sharedPresenceTTL).Err()
}

func (s *sharedStore) setOnlineMany(ctx context.Context, clients map[string]string, activeHosts []string) {
	client := s.client()
	if client == nil || len(clients) == 0 {
		return
	}
	active := s.key("active")
	pipe := client.Pipeline()
	for userID, connID := range clients {
		pipe.Set(ctx, s.key("online", userID), s.instanceID+"|"+connID, sharedPresenceTTL)
	}
	for _, host := range activeHosts {
		pipe.SAdd(ctx, active, host)
	}
	pipe.Expire(ctx, active, sharedSessionTTL)
	_, _ = pipe.Exec(ctx)
}

func (s *sharedStore) online(ctx context.Context, userID string) (instance, connID string, ok bool) {
	client := s.client()
	if client == nil {
		return "", "", false
	}
	val, err := client.Get(ctx, s.key("online", userID)).Result()
	if err != nil || val == "" {
		return "", "", false
	}
	for i := 0; i < len(val); i++ {
		if val[i] == '|' {
			return val[:i], val[i+1:], true
		}
	}
	return val, "", true
}

func (s *sharedStore) setOffline(ctx context.Context, userID, connID string) {
	client := s.client()
	if client == nil {
		return
	}
	// 只有当前连接仍是 presence 的持有者时才删除，避免旧连接的清理
	// 误删刚重连到其它副本的新连接。
	instance, currentConn, ok := s.online(ctx, userID)
	if !ok || instance != s.instanceID || currentConn != connID {
		return
	}
	_ = client.Del(ctx, s.key("online", userID)).Err()
}

func (s *sharedStore) onlineMany(ctx context.Context, ids []string) (map[string]bool, error) {
	out := make(map[string]bool, len(ids))
	client := s.client()
	if client == nil || len(ids) == 0 {
		return out, nil
	}
	pipe := client.Pipeline()
	cmds := make([]*redis.StringCmd, len(ids))
	for i, id := range ids {
		cmds[i] = pipe.Get(ctx, s.key("online", id))
	}
	_, _ = pipe.Exec(ctx)
	var firstErr error
	for i, cmd := range cmds {
		val, err := cmd.Result()
		switch {
		case err == nil && val != "":
			out[ids[i]] = true
		case err != nil && err != redis.Nil && firstErr == nil:
			firstErr = err
		}
	}
	return out, firstErr
}

func (s *sharedStore) ensureHost(ctx context.Context, host string) error {
	client := s.client()
	if client == nil {
		return nil
	}
	active := s.key("active")
	pipe := client.Pipeline()
	pipe.SAdd(ctx, active, host)
	pipe.Expire(ctx, active, sharedSessionTTL)
	_, err := pipe.Exec(ctx)
	return err
}

func (s *sharedStore) join(ctx context.Context, host, guest string) error {
	client := s.client()
	if client == nil {
		return nil
	}
	txGuests := s.key("tx", host, "guests")
	guestTxs := s.key("guest", guest, "txs")
	active := s.key("active")
	pipe := client.Pipeline()
	pipe.SAdd(ctx, txGuests, guest)
	pipe.SAdd(ctx, guestTxs, host)
	pipe.SAdd(ctx, active, host)
	pipe.Expire(ctx, txGuests, sharedSessionTTL)
	pipe.Expire(ctx, guestTxs, sharedSessionTTL)
	pipe.Expire(ctx, active, sharedSessionTTL)
	_, err := pipe.Exec(ctx)
	return err
}

func (s *sharedStore) leave(ctx context.Context, host, guest string) error {
	client := s.client()
	if client == nil {
		return nil
	}
	pipe := client.Pipeline()
	pipe.SRem(ctx, s.key("tx", host, "guests"), guest)
	pipe.SRem(ctx, s.key("guest", guest, "txs"), host)
	_, err := pipe.Exec(ctx)
	return err
}

func (s *sharedStore) deleteHost(ctx context.Context, host string) ([]string, error) {
	client := s.client()
	if client == nil {
		return nil, nil
	}
	txGuests := s.key("tx", host, "guests")
	guests, err := client.SMembers(ctx, txGuests).Result()
	if err != nil && err != redis.Nil {
		return nil, err
	}
	pipe := client.Pipeline()
	pipe.Del(ctx, txGuests)
	pipe.SRem(ctx, s.key("active"), host)
	for _, guest := range guests {
		pipe.SRem(ctx, s.key("guest", guest, "txs"), host)
	}
	_, _ = pipe.Exec(ctx)
	return guests, nil
}

func (s *sharedStore) guests(ctx context.Context, host string) ([]string, error) {
	client := s.client()
	if client == nil {
		return nil, nil
	}
	guests, err := client.SMembers(ctx, s.key("tx", host, "guests")).Result()
	if err != nil {
		return nil, err
	}
	sort.Strings(guests)
	return guests, nil
}

func (s *sharedStore) guestHosts(ctx context.Context, guest string) ([]string, error) {
	client := s.client()
	if client == nil {
		return nil, nil
	}
	hosts, err := client.SMembers(ctx, s.key("guest", guest, "txs")).Result()
	if err != nil {
		return nil, err
	}
	sort.Strings(hosts)
	return hosts, nil
}

func (s *sharedStore) isActiveHost(ctx context.Context, host string) (bool, error) {
	client := s.client()
	if client == nil {
		return false, nil
	}
	return client.SIsMember(ctx, s.key("active"), host).Result()
}

func (s *sharedStore) isGuest(ctx context.Context, host, guest string) (bool, error) {
	client := s.client()
	if client == nil {
		return false, nil
	}
	return client.SIsMember(ctx, s.key("tx", host, "guests"), guest).Result()
}

func (s *sharedStore) putTicket(ctx context.Context, ticket sessionTicket) error {
	client := s.client()
	if client == nil {
		return nil
	}
	key := s.key("ticket", ticket.transmissionID, ticket.guest)
	pipe := client.Pipeline()
	pipe.HSet(ctx, key, map[string]any{
		"transmission_id": ticket.transmissionID,
		"host":            ticket.host,
		"guest":           ticket.guest,
		"token":           ticket.token,
		"host_ready":      bool01(ticket.hostReady),
		"guest_ready":     bool01(ticket.guestReady),
	})
	pipe.Expire(ctx, key, sharedTicketTTL)
	pipe.SAdd(ctx, s.key("tickets", ticket.host), key)
	pipe.SAdd(ctx, s.key("tickets", ticket.guest), key)
	pipe.Expire(ctx, s.key("tickets", ticket.host), sharedTicketTTL)
	pipe.Expire(ctx, s.key("tickets", ticket.guest), sharedTicketTTL)
	_, err := pipe.Exec(ctx)
	return err
}

func (s *sharedStore) getTicket(ctx context.Context, host, guest string) (*sessionTicket, bool) {
	client := s.client()
	if client == nil {
		return nil, false
	}
	key := s.key("ticket", host, guest)
	fields, err := client.HGetAll(ctx, key).Result()
	if err != nil || len(fields) == 0 {
		return nil, false
	}
	t := &sessionTicket{
		transmissionID: fields["transmission_id"],
		host:           fields["host"],
		guest:          fields["guest"],
		token:          fields["token"],
		hostReady:      fields["host_ready"] == "1",
		guestReady:     fields["guest_ready"] == "1",
	}
	return t, t.transmissionID != "" && t.token != ""
}

func (s *sharedStore) setTicketReady(ctx context.Context, host, guest, userID string) bool {
	client := s.client()
	if client == nil {
		return false
	}
	key := s.key("ticket", host, guest)
	field := "guest_ready"
	if userID == host {
		field = "host_ready"
	}
	// Lua 保证「写入本端 ready + 检查双端 ready」原子完成：
	// 两次 session_report 并发时只有后完成的一次返回 1，避免重复 session_resumed。
	const script = `
if redis.call('EXISTS', KEYS[1]) == 0 then return -1 end
redis.call('HSET', KEYS[1], ARGV[1], '1')
redis.call('EXPIRE', KEYS[1], ARGV[2])
if redis.call('HGET', KEYS[1], 'host_ready') == '1' and
   redis.call('HGET', KEYS[1], 'guest_ready') == '1' then
  return 1
end
return 0`
	res, err := client.Eval(ctx, script, []string{key}, field, int(sharedTicketTTL/time.Second)).Int()
	if err != nil {
		return false
	}
	return res == 1
}

func (s *sharedStore) deleteTicket(ctx context.Context, host, guest string) {
	client := s.client()
	if client == nil {
		return
	}
	key := s.key("ticket", host, guest)
	pipe := client.Pipeline()
	pipe.Del(ctx, key)
	pipe.SRem(ctx, s.key("tickets", host), key)
	pipe.SRem(ctx, s.key("tickets", guest), key)
	_, _ = pipe.Exec(ctx)
}

func (s *sharedStore) deleteTicketsForUser(ctx context.Context, userID string) {
	client := s.client()
	if client == nil {
		return
	}
	index := s.key("tickets", userID)
	keys, err := client.SMembers(ctx, index).Result()
	if err == nil {
		for _, key := range keys {
			fields, ferr := client.HGetAll(ctx, key).Result()
			if ferr == nil && len(fields) > 0 {
				pipe := client.Pipeline()
				pipe.Del(ctx, key)
				if host := fields["host"]; host != "" {
					pipe.SRem(ctx, s.key("tickets", host), key)
				}
				if guest := fields["guest"]; guest != "" {
					pipe.SRem(ctx, s.key("tickets", guest), key)
				}
				_, _ = pipe.Exec(ctx)
			}
		}
	}
	_ = client.Del(ctx, index).Err()
}

func (s *sharedStore) sessions(ctx context.Context) ([]SessionView, error) {
	client := s.client()
	if client == nil {
		return nil, nil
	}
	hosts, err := client.SMembers(ctx, s.key("active")).Result()
	if err != nil {
		return nil, err
	}
	sort.Strings(hosts)
	online, err := s.onlineMany(ctx, hosts)
	if err != nil {
		return nil, err
	}
	out := make([]SessionView, 0, len(hosts))
	for _, host := range hosts {
		if !online[host] && s.hub.localClient(host) == nil {
			// host 已离线：清掉残留的活跃标记，guest 集合由 TTL 兜底。
			_ = client.SRem(ctx, s.key("active"), host).Err()
			continue
		}
		guests, _ := s.guests(ctx, host)
		live := make([]string, 0, len(guests))
		for _, guest := range guests {
			if _, _, ok := s.online(ctx, guest); ok || s.hub.localClient(guest) != nil {
				live = append(live, guest)
			} else {
				_ = s.leave(ctx, host, guest)
			}
		}
		out = append(out, SessionView{TransmissionID: host, Host: host, Guests: live})
	}
	return out, nil
}

func (s *sharedStore) activeCount(ctx context.Context) (int, error) {
	client := s.client()
	if client == nil {
		return 0, nil
	}
	n, err := client.SCard(ctx, s.key("active")).Result()
	return int(n), err
}

func (s *sharedStore) deliver(ctx context.Context, target string, payload []byte) bool {
	instance, _, ok := s.online(ctx, target)
	if !ok {
		return false
	}
	if instance == s.instanceID {
		return s.hub.deliverLocal(target, payload)
	}
	return s.publish(ctx, instance, busEnvelope{Target: target, Data: payload})
}

func (s *sharedStore) kick(ctx context.Context, target string) bool {
	instance, _, ok := s.online(ctx, target)
	if !ok {
		return false
	}
	if instance == s.instanceID {
		return s.hub.kickLocal(target)
	}
	return s.kickInstance(ctx, instance, target)
}

func (s *sharedStore) kickInstance(ctx context.Context, instance, target string) bool {
	if instance == "" || instance == s.instanceID {
		return false
	}
	return s.publish(ctx, instance, busEnvelope{Target: target, Kind: "kick"})
}

func bool01(v bool) string {
	if v {
		return "1"
	}
	return "0"
}
