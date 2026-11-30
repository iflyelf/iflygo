package crossdesk

import (
	"context"
	"net"
	"net/http"
	"net/http/httptest"
	"os"
	"strconv"
	"strings"
	"testing"
	"time"

	"github.com/iflyelf/iflygo/internal/pkg/cache"
)

// TestSignalingAcrossReplicas 验证两个 console 通过 Redis 共享信令：
// host 连副本 A、guest 连副本 B，仍能完成 join/ticket/offer/answer/leave。
//
// 需要真实 Redis：IFLYGO_TEST_REDIS_ADDR=127.0.0.1:6379 go test ./internal/crossdesk
func TestSignalingAcrossReplicas(t *testing.T) {
	addr := strings.TrimSpace(os.Getenv("IFLYGO_TEST_REDIS_ADDR"))
	if addr == "" {
		t.Skip("未设置 IFLYGO_TEST_REDIS_ADDR，跳过 Redis 多副本测试")
	}
	host, portText, err := net.SplitHostPort(addr)
	if err != nil {
		t.Fatalf("IFLYGO_TEST_REDIS_ADDR 无效: %v", err)
	}
	port, _ := strconv.Atoi(portText)
	redisCache := cache.New(cache.Options{
		Enabled: true, Mode: "single", Host: host, Port: port,
		Prefix: "iflygo-test-" + strconv.FormatInt(time.Now().UnixNano(), 36) + ":",
	})
	if !redisCache.Enabled() {
		t.Skipf("Redis 不可用: %s", redisCache.Status().LastError)
	}
	defer redisCache.Close()

	store := newMemStore()
	turn := TurnConfig{Host: "turn.example.com", Port: 3478, Secret: "secret", TTL: time.Hour}
	h1 := NewHub(store, turn, func() bool { return true }, nil)
	h2 := NewHub(store, turn, func() bool { return true }, nil)
	h1.SetCache(redisCache)
	h2.SetCache(redisCache)

	ctx, cancel := context.WithCancel(context.Background())
	defer cancel()
	h1.Start(ctx)
	h2.Start(ctx)
	defer h1.Close()
	defer h2.Close()
	readyCtx, readyCancel := context.WithTimeout(ctx, 5*time.Second)
	defer readyCancel()
	if !h1.WaitSharedReady(readyCtx) || !h2.WaitSharedReady(readyCtx) {
		t.Fatalf("两个副本的 Redis 订阅未就绪")
	}

	srv1 := httptest.NewServer(http.HandlerFunc(h1.ServeWS))
	defer srv1.Close()
	srv2 := httptest.NewServer(http.HandlerFunc(h2.ServeWS))
	defer srv2.Close()

	hostWS := dial(t, "ws"+strings.TrimPrefix(srv1.URL, "http"))
	defer hostWS.Close(1000, "")
	guestWS := dial(t, "ws"+strings.TrimPrefix(srv2.URL, "http"))
	defer guestWS.Close(1000, "")

	hostWS.send(t, map[string]any{"type": "login", "user_id": ""})
	hostLogin := hostWS.read(t)
	if hostLogin["status"] != "success" {
		t.Fatalf("host 登录失败: %v", hostLogin)
	}
	hostID, hostPwd, ok := strings.Cut(hostLogin["user_id"].(string), "@")
	if !ok {
		t.Fatalf("host user_id 格式错误: %v", hostLogin["user_id"])
	}

	guestWS.send(t, map[string]any{"type": "login", "user_id": "web"})
	guestLogin := guestWS.read(t)
	if guestLogin["status"] != "success" {
		t.Fatalf("guest 登录失败: %v", guestLogin)
	}
	guestID := guestLogin["user_id"].(string)

	guestWS.send(t, map[string]any{
		"type": "join_transmission", "user_id": guestID,
		"transmission_id": hostID + "@" + hostPwd,
	})
	join := hostWS.read(t)
	if join["type"] != "user_join_transmission" || join["user_id"] != guestID {
		t.Fatalf("host 未收到跨副本 join: %v", join)
	}
	hostTicket := hostWS.read(t)
	if hostTicket["type"] != "session_ticket" {
		t.Fatalf("host 未收到跨副本 session_ticket: %v", hostTicket)
	}
	guestTicket := guestWS.read(t)
	if guestTicket["type"] != "session_ticket" {
		t.Fatalf("guest 未收到 session_ticket: %v", guestTicket)
	}
	token, _ := hostTicket["token"].(string)
	if token == "" || token != guestTicket["token"] {
		t.Fatalf("session_ticket token 不一致: host=%v guest=%v", token, guestTicket["token"])
	}

	hostWS.send(t, map[string]any{
		"type": "offer", "transmission_id": hostID, "user_id": hostID,
		"remote_user_id": guestID, "sdp": "v=0 offer",
	})
	offer := guestWS.read(t)
	if offer["type"] != "offer" || offer["sdp"] != "v=0 offer" {
		t.Fatalf("guest 未收到跨副本 offer: %v", offer)
	}
	if offer["turn"] == nil {
		t.Fatalf("offer 应包含 TURN 凭据: %v", offer)
	}

	guestWS.send(t, map[string]any{
		"type": "answer", "transmission_id": hostID, "user_id": guestID,
		"remote_user_id": hostID, "sdp": "v=0 answer",
	})
	answer := hostWS.read(t)
	if answer["type"] != "answer" || answer["sdp"] != "v=0 answer" {
		t.Fatalf("host 未收到跨副本 answer: %v", answer)
	}

	// 任一副本都应能看到全局会话。
	sessions := h2.Sessions()
	if len(sessions) != 1 || sessions[0].TransmissionID != hostID || len(sessions[0].Guests) != 1 || sessions[0].Guests[0] != guestID {
		t.Fatalf("跨副本会话视图不正确: %+v", sessions)
	}

	// 跨副本在线状态。
	guestWS.send(t, map[string]any{
		"type": "recent_connections_presence", "devices": []string{hostID},
	})
	presence := guestWS.read(t)
	devices, _ := presence["devices"].([]any)
	if len(devices) != 1 {
		t.Fatalf("presence 返回不正确: %v", presence)
	}
	if item, _ := devices[0].(map[string]any); item["online"] != true {
		t.Fatalf("host 应显示在线: %v", presence)
	}

	// 双方 session_report 后应收到 session_resumed。
	hostWS.send(t, map[string]any{
		"type": "session_report", "transmission_id": hostID,
		"guest_id": guestID, "token": token, "alive": true,
	})
	guestWS.send(t, map[string]any{
		"type": "session_report", "transmission_id": hostID,
		"guest_id": guestID, "token": token, "alive": true,
	})
	if ack := hostWS.read(t); ack["type"] != "session_resumed" {
		t.Fatalf("host 未收到 session_resumed: %v", ack)
	}
	if ack := guestWS.read(t); ack["type"] != "session_resumed" {
		t.Fatalf("guest 未收到 session_resumed: %v", ack)
	}

	guestWS.send(t, map[string]any{
		"type": "user_leave_transmission", "transmission_id": hostID, "user_id": guestID,
	})
	leave := hostWS.read(t)
	if leave["type"] != "user_leave_transmission" || leave["user_id"] != guestID {
		t.Fatalf("host 未收到跨副本 leave: %v", leave)
	}
	if _, ok := h1.getTicket(ctx, hostID, guestID); ok {
		t.Fatalf("离开后 ticket 仍存在")
	}

	// 重新加入后由 host 侧副本远端断开 guest。
	guestWS.send(t, map[string]any{
		"type": "join_transmission", "user_id": guestID,
		"transmission_id": hostID + "@" + hostPwd,
	})
	if join := hostWS.read(t); join["type"] != "user_join_transmission" {
		t.Fatalf("重新加入时 host 未收到 join: %v", join)
	}
	hostWS.read(t)  // session_ticket
	guestWS.read(t) // session_ticket
	if !h1.DisconnectGuest(hostID, guestID) {
		t.Fatalf("跨副本 DisconnectGuest 应成功")
	}
	if got := guestWS.read(t); got["type"] != "user_leave_transmission" {
		t.Fatalf("guest 未收到远端断开通知: %v", got)
	}
	if got := hostWS.read(t); got["type"] != "user_leave_transmission" {
		t.Fatalf("host 未收到 guest 离开通知: %v", got)
	}

	// 管理员在副本 A 踢掉副本 B 上的连接。
	if !h1.Kick(guestID) {
		t.Fatalf("跨副本 Kick 应成功")
	}
	deadline := time.Now().Add(2 * time.Second)
	for h2.localClient(guestID) != nil && time.Now().Before(deadline) {
		time.Sleep(10 * time.Millisecond)
	}
	if h2.localClient(guestID) != nil {
		t.Fatalf("跨副本 Kick 后 guest 连接仍存在")
	}

	// host 主动结束后不再接单（心跳不能把它重新加回 active）。
	hostWS.send(t, map[string]any{
		"type": "user_leave_transmission", "transmission_id": hostID, "user_id": hostID,
	})
	deadline = time.Now().Add(2 * time.Second)
	for h1.isActiveHost(ctx, hostID) && time.Now().Before(deadline) {
		time.Sleep(10 * time.Millisecond)
	}
	if h1.isActiveHost(ctx, hostID) {
		t.Fatalf("host 离开后仍处于可接单状态")
	}
}
