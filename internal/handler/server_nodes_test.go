package handler

import "testing"

func TestNormalizeServerNodePublicHost(t *testing.T) {
	cases := []struct {
		in      string
		want    string
		wantErr bool
	}{
		{in: "", want: ""},
		{in: "203.0.113.10", want: "203.0.113.10"},
		{in: " 2001:db8::10 ", want: "2001:db8::10"},
		{in: "[2001:db8::10]", want: "2001:db8::10"},
		{in: "node.example.com", want: "node.example.com"},
		{in: "https://node.example.com", wantErr: true},
		{in: "node.example.com:4242", wantErr: true},
		{in: "node example.com", wantErr: true},
	}
	for _, tc := range cases {
		got, err := normalizeServerNodePublicHost(tc.in)
		if (err != nil) != tc.wantErr {
			t.Fatalf("normalize(%q) err=%v, wantErr=%v", tc.in, err, tc.wantErr)
		}
		if !tc.wantErr && got != tc.want {
			t.Fatalf("normalize(%q)=%q, want %q", tc.in, got, tc.want)
		}
	}
}

func TestValidateServerNodeEndpoint(t *testing.T) {
	if err := validateServerNodeEndpoint("lighthouse", "", 0); err == nil {
		t.Fatal("lighthouse 缺少公网地址应报错")
	}
	if err := validateServerNodeEndpoint("relay", "203.0.113.10", 0); err == nil {
		t.Fatal("relay 缺少公网端口应报错")
	}
	if err := validateServerNodeEndpoint("lighthouse,relay", "203.0.113.10", 6688); err != nil {
		t.Fatalf("合法 lighthouse/relay 被拒绝: %v", err)
	}
	if err := validateServerNodeEndpoint("edge", "edge.example.com", 443); err != nil {
		t.Fatalf("合法 edge 被拒绝: %v", err)
	}
	if err := validateServerNodeEndpoint("gateway", "", 0); err != nil {
		t.Fatalf("gateway 未填公网地址应允许: %v", err)
	}
	if err := validateServerNodeEndpoint("gateway", "203.0.113.20", 0); err == nil {
		t.Fatal("gateway 填了公网地址但缺端口应报错")
	}
}
