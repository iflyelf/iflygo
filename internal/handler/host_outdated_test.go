package handler

import (
	"crypto/sha256"
	"encoding/hex"
	"fmt"
	"net/http/httptest"
	"os"
	"path/filepath"
	"testing"
	"time"

	"github.com/iflyelf/iflygo/internal/auth"
	"github.com/iflyelf/iflygo/internal/config"
)

// TestUpgradeStatusNoneUsesTargetHash 验证主机筛选「未升级」与
// Agent 版本分布「旧版本」同口径：按目标二进制 SHA256/版本判断，
// 而不是只看向自升级指令。
func TestUpgradeStatusNoneUsesTargetHash(t *testing.T) {
	db, sc := setupHostDB(t)
	dir := t.TempDir()
	content := "new-linux-amd64"
	if err := os.WriteFile(filepath.Join(dir, "upgrade-agent-linux-amd64"), []byte(content), 0o755); err != nil {
		t.Fatal(err)
	}
	sum := sha256.Sum256([]byte(content))
	newHash := hex.EncodeToString(sum[:])

	sc.Config = config.Default()
	sc.Config.Server.AgentBinaryDir = dir
	sc.Version = "v-test"

	insert := func(hash, version, osFamily, arch, variant string) int64 {
		id, _ := insertTestHost(t, db, 1)
		agentID := fmt.Sprintf("outdated-agent-%d-%d", id, time.Now().UnixNano())
		if _, err := db.Exec(`UPDATE hosts SET os_family=$2, os_type=$3, arch=$4,
			agent_id=$5, agent_version=$6, agent_build_version=$6,
			agent_build_variant=$7, agent_build_hash=$8,
			agent_status='online', last_seen=NOW() WHERE id=$1`,
			id, osFamily, osFamily, arch, agentID, version, variant, hash); err != nil {
			t.Fatal(err)
		}
		return id
	}

	latest := insert(newHash, "v-test", "rhel", "amd64", "")
	outdated := insert("deadbeef", "v-test", "rhel", "amd64", "")
	missingTarget := insert("", "v-test", "rhel", "arm64", "")

	req := httptest.NewRequest("GET", "/api/hosts?upgrade_status=none", nil)
	req = req.WithContext(auth.WithUser(req.Context(), hostTestUser(1)))
	where, args, _ := hostListFilter(sc, req)
	rows, err := db.Query(`SELECT id FROM hosts h`+where+` ORDER BY id`, args...)
	if err != nil {
		t.Fatalf("查询未升级主机失败: %v", err)
	}
	defer rows.Close()
	got := []int64{}
	for rows.Next() {
		var id int64
		if err := rows.Scan(&id); err != nil {
			t.Fatal(err)
		}
		got = append(got, id)
	}
	if err := rows.Err(); err != nil {
		t.Fatal(err)
	}
	if len(got) != 2 || got[0] != outdated || got[1] != missingTarget {
		t.Fatalf("未升级筛选结果不正确: got=%v want=[%d %d] (latest=%d)", got, outdated, missingTarget, latest)
	}
}
