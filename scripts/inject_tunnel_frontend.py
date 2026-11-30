#!/usr/bin/env python3
"""前端合并：把 upgrade_mgr 前端作为主控制台，注入 iflygo 隧道管理视图。

用法（在仓库根目录）：
    python3 scripts/inject_tunnel_frontend.py

流程：
  1. 从 third_party/upgrade_mgr/web/dist 复制 index.html / assets / favicon 到 web/dist；
  2. 在 assets/app.js 中注入「隧道管理」下拉菜单 + 5 个视图（客户端/网络/节点/路由/域名）；
  3. 复制 quickstart.json。

upgrade_mgr 前端更新后，重新运行本脚本即可重新合并（隧道视图代码集中在本文件，
不随 upgrade_mgr 更新丢失）。
"""

import os
import re
import shutil

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "third_party", "upgrade_mgr", "web", "dist")
DST = os.path.join(ROOT, "web", "dist")

# 注入视图的补充样式（追加到 app.css 末尾）
EXTRA_CSS = """
/* iflygo 注入视图（隧道/DDNSTO/Liaison）补充样式 */
.form-row2 { display: flex; gap: 8px; flex-wrap: wrap; margin: 8px 0; }
.form-row2 input, .form-row2 select { flex: 1; min-width: 120px; }
.ssh-xterm { margin-top: 8px; }
.ssh-xterm .xterm { padding: 8px; border-radius: 8px; }
.file-content { background: #f5f2ec; padding: 12px; border-radius: 8px; overflow-x: auto; font-size: 12px; max-height: 360px; }
.vnc-wrap { margin-top: 8px; }

/* 隧道管理弹窗：表单随屏幕自适应，长文本/长地址自动换行，避免溢出 */
.tunnel-modal { max-width: 760px; width: 100%; }
.tunnel-modal .field { margin: 10px 0; }
.tunnel-modal .field label,
.tunnel-modal .modal-head h3 { overflow-wrap: anywhere; word-break: break-word; }
.tunnel-modal input, .tunnel-modal select {
  width: 100%; box-sizing: border-box; min-width: 0;
}
.tunnel-table { width: 100%; }
.tunnel-table th, .tunnel-table td {
  overflow-wrap: anywhere; word-break: break-word; vertical-align: top;
}
.tunnel-table .tunnel-name { min-width: 96px; }
.tunnel-table .tunnel-wrap { min-width: 110px; }
.tunnel-actions { display: flex; flex-wrap: wrap; gap: 6px; }
.tunnel-script {
  width: 100%; box-sizing: border-box; min-height: 320px; padding: 12px;
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  font-size: 12px; line-height: 1.55; white-space: pre; overflow: auto;
  background: var(--panel-bg); color: var(--text-color);
  border: 1px solid var(--border-color); border-radius: 8px;
}
@media (max-width: 720px) { .tunnel-script { min-height: 240px; font-size: 11px; } }
@media (max-width: 720px) {
  .tunnel-modal { max-width: 100%; padding: 12px; }
  .tunnel-table { font-size: 12px; }
  .tunnel-table .tunnel-name { min-width: 72px; }
  .tunnel-table .tunnel-wrap { min-width: 84px; }
}
@media (max-width: 520px) {
  .tunnel-actions { flex-direction: column; align-items: stretch; }
  .tunnel-actions .btn { width: 100%; }
}

/* CrossDesk 集成 */
.crossdesk-frame {
  width: 100%; height: calc(100vh - 240px); min-height: 480px;
  border: 1px solid var(--border-color); border-radius: 8px; background: #fff;
}
.crossdesk-features { display: grid; grid-template-columns: repeat(auto-fit, minmax(280px, 1fr)); gap: 8px; }
.crossdesk-feature { padding: 8px 10px; border: 1px solid var(--border-color); border-radius: 8px; background: var(--panel-bg); font-size: 13px; overflow-wrap: anywhere; }
.crossdesk-user-list { display: flex; flex-direction: column; gap: 6px; margin: 8px 0; max-height: 260px; overflow: auto; }
.deskhub-modal { max-width: none; width: 100%; height: 92vh; display: flex; flex-direction: column; }
.deskhub-grid { flex: 1; display: grid; grid-template-columns: repeat(auto-fit, minmax(320px, 1fr)); gap: 8px; overflow: auto; }
.deskhub-cell { border: 1px solid var(--border-color); border-radius: 8px; overflow: hidden; background: var(--panel-bg); min-height: 260px; }
.deskhub-head { display: flex; align-items: center; justify-content: space-between; gap: 8px; padding: 6px 8px; }
.deskhub-frame { width: 100%; height: 330px; border: 0; background: #fff; }
@media (max-width: 720px) { .deskhub-grid { grid-template-columns: 1fr; } .deskhub-frame { height: 280px; } }
@media (max-width: 720px) { .crossdesk-frame { min-height: 360px; height: 70vh; } }
"""

# ---------------------------------------------------------------------------
# 隧道管理视图 JS 片段（适配 upgrade_mgr 前端的 h()/api()/switchView() 约定）
# ---------------------------------------------------------------------------
TUNNEL_JS = r'''
  // ===== iflygo 隧道管理（inject_tunnel_frontend.py 注入，勿手改）=====
  state.tunnelSection = 'clients';
  state.tunnelNetworks = [];
  state.tunnelClients = [];
  state.tunnelServerNodes = [];
  state.tunnelRoutes = [];
  state.tunnelEdgeServices = [];
  state.tunnelRouteNetwork = 0;
  state.tunnelMsg = '';
  state.tunnelOk = false;
  state.tunnelLoaded = false;
  state.tunnelSettings = null;
  state.tunnelParamsNet = 0;
  state.tunnelParamsDetail = null;
  state.tunnelParamsDetailFor = 0;
  state.tunnelNATStatus = null;
  state.tunnelNATFor = 0;

  function tunnelSetMsg(ok, text) { state.tunnelMsg = text || ''; state.tunnelOk = !!ok; }
  function tunnelMsgEl() {
    if (!state.tunnelMsg) return null;
    return h('div', { class: state.tunnelOk ? 'hint' : 'err field', role: 'alert' }, [state.tunnelMsg]);
  }
  function tunnelReload() { return tunnelLoadAll().then(render); }
  function tunnelLoadAll() {
    return Promise.all([
      api('/api/networks').catch(function () { return []; }),
      api('/api/clients').catch(function () { return []; }),
      api('/api/server-nodes').catch(function () { return []; }),
      api('/api/edge-services').catch(function () { return []; })
    ]).then(function (r) {
      state.tunnelNetworks = r[0] || [];
      state.tunnelClients = r[1] || [];
      state.tunnelServerNodes = r[2] || [];
      state.tunnelEdgeServices = r[3] || [];
      return tunnelLoadRoutes();
    });
  }
  function tunnelLoadRoutes() {
    var nid = state.tunnelRouteNetwork || (state.tunnelNetworks[0] && state.tunnelNetworks[0].id) || 0;
    state.tunnelRouteNetwork = nid;
    if (!nid) { state.tunnelRoutes = []; return Promise.resolve(); }
    return api('/api/networks/' + nid + '/routes').then(function (d) {
      state.tunnelRoutes = d || [];
    }).catch(function () { state.tunnelRoutes = []; });
  }
  function tunnelNetSelect(value, onchange) {
    var opts = state.tunnelNetworks.map(function (n) {
      return h('option', { value: n.id }, [n.name + ' (' + (n.cidr4 || '') + ')']);
    });
    var sel = h('select', onchange ? { onchange: onchange } : {}, opts);
    if (value != null) sel.value = value;
    return sel;
  }
  function tunnelView() {
    if (!state.tunnelLoaded) { state.tunnelLoaded = true; tunnelLoadAll().then(render); }
    var body;
    switch (state.tunnelSection) {
      case 'clientSettings': body = tunnelClientSettingsView(); break;
      case 'networks': body = tunnelNetworksView(); break;
      case 'serverNodes': body = tunnelServerNodesView(); break;
      case 'routes': body = tunnelRoutesView(); break;
      case 'edgeServices': body = tunnelEdgeServicesView(); break;
      default: body = tunnelClientsView();
    }
    return h('div', {}, [
      h('div', { class: 'muted' }, ['管理 overlay 网络、客户端、服务端节点、不安全路由与边缘服务。']),
      tunnelMsgEl(),
      body
    ]);
  }

  // ---------- 通用弹窗表单（所有编辑/创建操作均在弹窗内完成）----------
  function tunnelCloseModal(mask) {
    if (mask && mask.parentNode) { mask.parentNode.removeChild(mask); }
  }
  function tunnelInput(attrs) { return h('input', attrs || {}, []); }
  function tunnelSelect(options, value) {
    var sel = h('select', {}, options.map(function (o) { return h('option', { value: o[0] }, [o[1]]); }));
    if (value != null) { sel.value = String(value); }
    return sel;
  }
  function tunnelFormModal(opts) {
    var errBox = h('div', { class: 'err field', style: 'display:none' }, []);
    var submit = h('button', { class: 'btn primary', type: 'button' }, [opts.submitText || '保存']);
    var cancel = h('button', { class: 'btn ghost', type: 'button' }, ['取消']);
    var children = [h('div', { class: 'modal-head' }, [h('h3', {}, [opts.title || '编辑']), cancel])];
    (opts.fields || []).forEach(function (f) {
      if (!f) return;
      children.push(field(f.label, f.input, f.hint));
    });
    if (opts.extra) { children.push(opts.extra); }
    children.push(errBox);
    children.push(h('div', { class: 'toolbar' }, [submit]));
    var mask = h('div', {
      class: 'modal-mask',
      onclick: function (e) { if (e.target === mask) { tunnelCloseModal(mask); } }
    }, [h('div', { class: 'modal tunnel-modal', role: 'dialog', 'aria-modal': 'true' }, children)]);
    cancel.onclick = function () { tunnelCloseModal(mask); };
    submit.onclick = function () {
      errBox.style.display = 'none';
      submit.disabled = true;
      var old = submit.textContent;
      submit.textContent = '保存中…';
      Promise.resolve().then(function () { return opts.onSubmit(); }).then(function () {
        tunnelCloseModal(mask);
        if (opts.after) { opts.after(); } else { render(); }
      }).catch(function (e) {
        submit.disabled = false;
        submit.textContent = old;
        errBox.textContent = (e && e.message) || String(e);
        errBox.style.display = '';
      });
    };
    document.body.appendChild(mask);
    if (opts.focus && opts.focus.focus) { opts.focus.focus(); }
    return mask;
  }
  function tunnelClientSettingsFields(cs) {
    cs = cs || {};
    var dnsMode = tunnelSelect([
      ['inherit', '跟随网络/全局默认'],
      ['on', '启用服务端 DNS'],
      ['off', '关闭服务端 DNS']
    ], cs.use_server_dns === true ? 'on' : (cs.use_server_dns === false ? 'off' : 'inherit'));
    var dns = tunnelInput({ placeholder: '如 10.77.0.1（留空跟随默认）', value: cs.dns || '' });
    var mtu = tunnelInput({ type: 'number', min: 576, max: 9000, placeholder: '0 = 跟随默认', value: cs.mtu || '' });
    var interval = tunnelInput({ placeholder: '如 30s（留空跟随默认）', value: cs.interval || '' });
    var mode = tunnelSelect([
      ['inherit', '跟随默认'], ['auto', 'auto'], ['tcp', 'tcp'], ['udp', 'udp']
    ], cs.data_plane_mode || 'inherit');
    var dnsRoute = tunnelSelect([
      ['inherit', '跟随全局'], ['on', '启用'], ['off', '关闭']
    ], cs.dns_route === true ? 'on' : (cs.dns_route === false ? 'off' : 'inherit'));
    var dnsGw = tunnelInput({ value: cs.dns_gateway || '', placeholder: '覆盖网络 DNS 网关（overlay IP，可选）' });
    return {
      fields: [
        { label: '服务端 DNS', input: dnsMode, hint: '可单独关闭该主机的服务端 DNS；关闭后不下发 DNS。' },
        { label: 'DNS（覆盖网络/全局）', input: dns },
        { label: '公网 DNS 主机路由', input: dnsRoute, hint: 'DNS 不在 overlay 网段时，下发 /32 或 /128 主机路由经网关；需在网关执行 NAT 脚本。' },
        { label: 'DNS 网关（覆盖网络）', input: dnsGw, hint: '多网关场景下可单独指定该主机的 DNS 下一跳；留空跟随网络配置。' },
        { label: '客户端 MTU（0=跟随默认）', input: mtu },
        { label: '心跳间隔（如 30s）', input: interval },
        { label: '数据面模式', input: mode }
      ],
      read: function () {
        var out = {};
        var dm = dnsMode.value;
        if (dm === 'on') { out.use_server_dns = true; }
        else if (dm === 'off') { out.use_server_dns = false; }
        out.dns = dns.value.trim();
        var dr = dnsRoute.value;
        if (dr === 'on') { out.dns_route = true; }
        else if (dr === 'off') { out.dns_route = false; }
        out.dns_gateway = dnsGw.value.trim();
        var m = Number(mtu.value || 0);
        if (m > 0) { out.mtu = m; }
        out.interval = interval.value.trim();
        if (mode.value !== 'inherit') { out.data_plane_mode = mode.value; }
        return out;
      }
    };
  }
  function tunnelClientSummary(c) {
    var cs = c.client_settings || {};
    var parts = [];
    if (cs.use_server_dns === false) { parts.push('DNS:关闭'); }
    else if (cs.use_server_dns === true) { parts.push('DNS:启用'); }
    if (cs.dns) { parts.push('DNS=' + cs.dns); }
    if (cs.mtu) { parts.push('MTU=' + cs.mtu); }
    if (cs.interval) { parts.push('心跳=' + cs.interval); }
    if (cs.data_plane_mode) { parts.push('数据面=' + cs.data_plane_mode); }
    if (cs.dns_route === true) { parts.push('DNS路由=开'); }
    else if (cs.dns_route === false) { parts.push('DNS路由=关'); }
    if (cs.dns_gateway) { parts.push('DNS网关=' + cs.dns_gateway); }
    return parts.length ? parts.join(' ') : '跟随网络/全局';
  }
  function tunnelNetName(id) {
    for (var i = 0; i < state.tunnelNetworks.length; i++) {
      if (state.tunnelNetworks[i].id === id) { return state.tunnelNetworks[i].name; }
    }
    return '#' + id;
  }

  function tunnelSettingsMap() {
    var m = {};
    (state.tunnelSettings || []).forEach(function (x) { if (x && x.key) { m[x.key] = x; } });
    return m;
  }
  function tunnelSettingValue(m, key, def) {
    return (m[key] && m[key].value != null) ? m[key].value : (def || '');
  }
  function tunnelOpenGlobalDefaults() {
    var m = tunnelSettingsMap();
    var dns = tunnelInput({ value: tunnelSettingValue(m, 'client.dns', ''), placeholder: '如 10.77.0.1（留空不启用）' });
    var mtu = tunnelInput({ type: 'number', min: 576, max: 9000, value: tunnelSettingValue(m, 'client.mtu', '1280') });
    var interval = tunnelInput({ value: tunnelSettingValue(m, 'client.interval', '30s') });
    var mode = tunnelSelect([['auto', 'auto'], ['tcp', 'tcp'], ['udp', 'udp']], tunnelSettingValue(m, 'tcp_relay.mode', 'auto'));
    var dnsRoute = tunnelSelect([['false', '关闭'], ['true', '启用']], tunnelSettingValue(m, 'client.dns_route', 'false'));
    var autoNAT = tunnelSelect([['true', '启用'], ['false', '关闭']], tunnelSettingValue(m, 'client.auto_nat', 'true'));
    var autoNATRetries = tunnelInput({ type: 'number', min: 1, max: 100, value: tunnelSettingValue(m, 'client.auto_nat_max_retries', '5') });
    var autoNATWebhook = tunnelInput({ value: tunnelSettingValue(m, 'client.auto_nat_webhook', ''), placeholder: 'https://hooks.example.com/iflygo' });
    var egressExclude = tunnelInput({ value: tunnelSettingValue(m, 'client.egress_exclude', ''), placeholder: '额外排除 CIDR，逗号分隔（可选）' });
    tunnelFormModal({
      title: '编辑客户端全局默认',
      fields: [
        { label: '客户端默认 DNS', input: dns, hint: '建议 overlay 内可达（如 10.77.0.1）；留空则不下发。' },
        { label: '客户端默认 MTU', input: mtu },
        { label: '客户端心跳间隔', input: interval },
        { label: '客户端默认数据面模式', input: mode, hint: 'auto：UDP 优先自动兜底 TCP；tcp：强制中继；udp：仅 UDP。' },
        { label: '公网 DNS 主机路由', input: dnsRoute, hint: '开启后公网 DNS 自动下发 /32 或 /128 主机路由，需网关 NAT（下方可生成脚本）。' },
        { label: '自动网关 NAT', input: autoNAT, hint: '网关匹配到 Agent 后自动应用 NAT；网关离线时自动切换。' },
        { label: 'NAT 最大重试次数', input: autoNATRetries, hint: '失败按 10 分钟退避；达到上限停止重试并告警。' },
        { label: 'NAT 告警 Webhook（可选）', input: autoNATWebhook, hint: '失败达到上限或恢复时 POST JSON；留空只写审计并在页面展示。' },
        { label: '全量出口全局排除网段', input: egressExclude, hint: '在内置内网/控制面排除策略之外追加。' }
      ],
      submitText: '保存全局默认',
      onSubmit: function () {
        var body = {
          'client.dns': dns.value.trim(),
          'client.mtu': String(Number(mtu.value || 0)),
          'client.interval': interval.value.trim(),
          'client.dns_route': dnsRoute.value,
          'client.auto_nat': autoNAT.value,
          'client.auto_nat_max_retries': String(Number(autoNATRetries.value || 5)),
          'client.auto_nat_webhook': autoNATWebhook.value.trim(),
          'client.egress_exclude': egressExclude.value.trim(),
          'tcp_relay.mode': mode.value
        };
        return api('/api/settings', { method: 'PUT', body: JSON.stringify(body) }).then(function () {
          tunnelSetMsg(true, '全局默认已保存，客户端下次心跳自动应用');
        });
      },
      after: function () { state.tunnelSettings = null; tunnelLoadAll().then(render); }
    });
  }
  function tunnelOpenNAT(n) {
    var detail = (state.tunnelParamsDetail && state.tunnelParamsDetail.id === n.id) ? state.tunnelParamsDetail : null;
    var gwNodes = state.tunnelServerNodes.filter(function (sn) {
      return String(sn.roles || '').indexOf('gateway') >= 0 && (sn.overlay_ip4 || sn.overlay_ip6);
    });
    var gwOpts = [['', '自动选择']];
    gwNodes.forEach(function (sn) {
      var ip = sn.overlay_ip4 || sn.overlay_ip6;
      gwOpts.push([ip, (sn.name || 'gateway') + ' (' + ip + ') · ' + (sn.health || 'unknown')]);
    });
    var curGw = (detail && detail.dns_gateway) || '';
    if (curGw && !gwOpts.some(function (o) { return o[0] === curGw; })) {
      gwOpts.push([curGw, curGw]);
    }
    var gwSel = tunnelSelect(gwOpts, curGw);
    var modeSel = tunnelSelect([
      ['dns', '仅公网 DNS 主机路由'],
      ['full', '全量公网出口（0.0.0.0/0 / ::/0）']
    ], 'dns');
    var dnsInput = tunnelInput({ value: (detail && detail.dns) || '', placeholder: '如 8.8.8.8,1.1.1.1；留空自动汇总' });
    var hostSel = h('select', {}, [h('option', { value: '' }, ['自动匹配网关 public_host'])]);
    var startNow = h('input', { type: 'checkbox', checked: true }, []);
    var msg = h('div', { class: 'hint' }, ['选择模式与网关后，可先预览脚本，再通过 Agent 自动执行。']);
    var scriptBox = h('textarea', { class: 'tunnel-script', rows: 12, readonly: 'readonly', spellcheck: 'false' }, ['点击「预览脚本」查看']);
    api('/api/hosts?size=500').then(function (d) {
      var list = (d && d.list) || [];
      list.forEach(function (host) {
        if (!host.agent_id) { return; }
        hostSel.appendChild(h('option', { value: host.ip }, [
          host.ip + (host.hostname ? ' (' + host.hostname + ')' : '') + ' · ' + (host.status || '')
        ]));
      });
    }).catch(function () {});
    function selectedNode() {
      var idx = gwSel.selectedIndex - 1;
      return idx >= 0 ? gwNodes[idx] : null;
    }
    function reqBody(start) {
      var sn = selectedNode();
      return {
        mode: modeSel.value,
        dns: dnsInput.value.trim(),
        gateway: gwSel.value,
        server_node_id: sn ? sn.id : 0,
        host_ip: hostSel.value,
        start: start
      };
    }
    function preview() {
      var q = '/api/networks/' + n.id + '/dns-nat?mode=' + encodeURIComponent(modeSel.value) +
        '&gateway=' + encodeURIComponent(gwSel.value);
      if (modeSel.value === 'dns') { q += '&dns=' + encodeURIComponent(dnsInput.value.trim()); }
      api(q).then(function (d) {
        scriptBox.value = d.script || '';
        msg.textContent = '脚本预览已生成（未执行）。';
      }).catch(function (e) { msg.textContent = e.message; });
    }
    function apply() {
      msg.textContent = '正在生成并提交…';
      api('/api/networks/' + n.id + '/nat/apply', {
        method: 'POST',
        body: JSON.stringify(reqBody(startNow.checked))
      }).then(function (d) {
        scriptBox.value = d.script || '';
        if (d.started) {
          msg.textContent = '已创建任务 #' + d.task_id + '，目标主机 ' + d.host_ip +
            '；Agent 下一次心跳自动执行。' +
            (d.egress_mode_changed ? ' 网络已切换为全量出口，客户端将自动拉取。' : '');
          tunnelSetMsg(true, msg.textContent);
        } else {
          msg.textContent = '脚本已生成，未提交执行。' + (d.egress_mode_changed ? ' 网络已切换为全量出口。' : '');
        }
      }).catch(function (e) { msg.textContent = e.message; });
    }
    var close = h('button', { class: 'btn ghost', type: 'button' }, ['关闭']);
    var previewBtn = h('button', { class: 'btn', type: 'button', onclick: preview }, ['预览脚本']);
    var applyBtn = h('button', { class: 'btn primary', type: 'button', onclick: apply }, ['通过 Agent 生成/执行']);
    var mask = h('div', {
      class: 'modal-mask',
      onclick: function (e) { if (e.target === mask) { tunnelCloseModal(mask); } }
    }, [
      h('div', { class: 'modal tunnel-modal' }, [
        h('div', { class: 'modal-head' }, [h('h3', {}, ['DNS NAT / 全量公网出口 · ' + (n.name || ('#' + n.id))]), close]),
        hint('DNS 模式只 NAT 公网 DNS；全量模式会为客户端下发「公网前缀集合」（自动排除内网/控制面），并在网关 NAT 所有 overlay 出公网流量。执行需要管理员权限且已开启 agent.allow_exec_mode。'),
        field('模式', modeSel),
        field('DNS（仅 DNS 模式）', dnsInput, '留空自动汇总全局/网络/每主机 DNS。'),
        field('网关', gwSel, '多网关场景可显式选择 DNS 网关；留空自动选择。'),
        field('执行主机（Agent）', hostSel, '留空按网关节点 public_host 自动匹配；也可直接选择已安装 Agent 的主机。'),
        h('label', { class: 'check' }, [startNow, ' 通过 Agent 自动执行（关闭则只生成脚本）']),
        msg,
        scriptBox,
        h('div', { class: 'toolbar' }, [previewBtn, applyBtn])
      ])
    ]);
    close.onclick = function () { tunnelCloseModal(mask); };
    document.body.appendChild(mask);
  }

  function tunnelClientSettingsView() {
    if (state.tunnelSettings === null) {
      state.tunnelSettings = [];
      api('/api/settings').then(function (d) {
        state.tunnelSettings = d || [];
        render();
      }).catch(function (e) {
        state.tunnelSettings = [];
        tunnelSetMsg(false, e.message);
        render();
      });
    }
    var m = tunnelSettingsMap();
    var nid = state.tunnelParamsNet || (state.tunnelNetworks[0] && state.tunnelNetworks[0].id) || 0;
    state.tunnelParamsNet = nid;
    if (nid && state.tunnelParamsDetailFor !== nid) {
      state.tunnelParamsDetailFor = nid;
      api('/api/networks/' + nid).then(function (d) {
        state.tunnelParamsDetail = d;
        render();
      }).catch(function () { state.tunnelParamsDetail = null; });
    }
    if (nid && state.tunnelNATFor !== nid) {
      state.tunnelNATFor = nid;
      state.tunnelNATStatus = null;
      api('/api/networks/' + nid + '/nat/status').then(function (d) {
        state.tunnelNATStatus = d || { items: [] };
        render();
      }).catch(function () { state.tunnelNATStatus = { items: [] }; });
    }
    var detail = state.tunnelParamsDetailFor === nid ? state.tunnelParamsDetail : null;
    var natStatus = state.tunnelNATFor === nid ? state.tunnelNATStatus : null;
    var nb = (detail && detail.nebula) || {};
    var netSel = tunnelNetSelect(nid, function () {
      state.tunnelParamsNet = Number(netSel.value);
      state.tunnelParamsDetail = null;
      state.tunnelParamsDetailFor = 0;
      state.tunnelNATStatus = null;
      state.tunnelNATFor = 0;
      render();
    });

    var globalRows = [
      ['客户端默认 DNS', tunnelSettingValue(m, 'client.dns', '') || '未设置'],
      ['客户端默认 MTU', tunnelSettingValue(m, 'client.mtu', '1280')],
      ['客户端心跳间隔', tunnelSettingValue(m, 'client.interval', '30s')],
      ['客户端默认数据面', tunnelSettingValue(m, 'tcp_relay.mode', 'auto')],
      ['公网 DNS 主机路由', tunnelSettingValue(m, 'client.dns_route', 'false') === 'true' ? '启用' : '关闭']
    ].map(function (r) {
      return h('tr', {}, [h('td', {}, [r[0]]), h('td', { class: 'tunnel-wrap' }, [String(r[1])])]);
    });

    var netRows = [
      ['网络级 DNS', (detail && detail.dns) || '跟随全局'],
      ['网络级 MTU', detail ? String(detail.mtu || '') : '—'],
      ['出口模式', (detail && detail.egress_mode) || '自动'],
      ['出口排除', (detail && detail.egress_exclude) || '内置内网/控制面策略'],
      ['加密算法', nb.cipher || '默认 aes-256-gcm'],
      ['监听端口', nb.listen_port || '默认'],
      ['Lighthouse 间隔', nb.lighthouse_interval ? nb.lighthouse_interval + 's' : '默认'],
      ['NAT 打洞 / 响应', (nb.punch ? '开' : '关') + ' / ' + (nb.punch_respond ? '开' : '关')],
      ['使用中继 / relays', (nb.use_relays ? '开' : '关') + ' / ' + ((nb.relays || []).join(', ') || '无')],
      ['TUN 设备 / MTU', (nb.tun_device || '默认') + ' / ' + (nb.tun_disabled ? '禁用' : '启用')],
      ['日志', (nb.log_level || 'info') + ' / ' + (nb.log_format || 'text')],
      ['统计', (nb.stats_type || '关闭') + (nb.stats_listen ? ' @ ' + nb.stats_listen : '')]
    ];
    if (natStatus && natStatus.items && natStatus.items.length) {
      natStatus.items.forEach(function (x) {
        var txt = (x.status || '—') + ' · 重试 ' + (x.retry_count || 0) + '/' + (x.max_retries || 0);
        if (x.alerted_at) { txt += ' · 已告警'; }
        if (x.last_error) { txt += ' · ' + String(x.last_error).slice(-80); }
        netRows.push(['NAT ' + x.mode, txt]);
      });
    } else if (natStatus) {
      netRows.push(['NAT 状态', '暂无自动 NAT 记录']);
    } else {
      netRows.push(['NAT 状态', '加载中…']);
    }
    netRows = netRows.map(function (r) {
      return h('tr', {}, [h('td', {}, [r[0]]), h('td', { class: 'tunnel-wrap' }, [String(r[1])])]);
    });

    var hostRows = state.tunnelClients.map(function (c) {
      return h('tr', {}, [
        h('td', { class: 'tunnel-name' }, [c.name || '']),
        h('td', {}, [c.ipv4 || '—']),
        h('td', { class: 'tunnel-wrap' }, [tunnelNetName(c.network_id)]),
        h('td', { class: 'tunnel-wrap' }, [tunnelClientSummary(c)]),
        h('td', {}, [h('div', { class: 'tunnel-actions' }, [
          h('button', { class: 'btn sm primary', onclick: function () { tunnelOpenClientEdit(c); } }, ['编辑'])
        ])])
      ]);
    });

    return h('div', {}, [
      h('div', { class: 'card' }, [
        h('div', { class: 'card-head' }, [
          h('h3', {}, ['客户端下发 · 全局默认']),
          h('button', { class: 'btn primary', onclick: function () { tunnelOpenGlobalDefaults(); } }, ['编辑全局默认'])
        ]),
        h('div', { class: 'muted' }, ['全局默认作用于所有客户端；网络级与主机级可逐层覆盖。保存后自动递增客户端配置版本。']),
        h('div', { class: 'table-wrap' }, [
          h('table', { class: 'tunnel-table' }, [
            h('thead', {}, [h('tr', {}, [h('th', {}, ['参数']), h('th', {}, ['当前值'])])]),
            h('tbody', {}, globalRows)
          ])
        ])
      ]),
      h('div', { class: 'card' }, [
        h('div', { class: 'card-head' }, [h('h3', {}, ['客户端下发 · 网络级']) ]),
        field('所属网络', netSel),
        h('div', { class: 'table-wrap' }, [
          h('table', { class: 'tunnel-table' }, [
            h('thead', {}, [h('tr', {}, [h('th', {}, ['参数']), h('th', {}, ['当前值'])])]),
            h('tbody', {}, netRows)
          ])
        ]),
        h('div', { class: 'toolbar', style: 'margin-top:10px' }, [
          h('button', { class: 'btn primary', onclick: function () { if (nid) { tunnelOpenNetworkEdit({ id: nid, name: nid === (detail && detail.id) ? detail.name : ('#' + nid) }); } } }, ['编辑网络级参数']),
          h('button', { class: 'btn', onclick: function () { if (nid) { tunnelOpenNAT({ id: nid, name: (detail && detail.name) || ('#' + nid) }); } } }, ['DNS NAT / 全量出口'])
        ])
      ]),
      h('div', { class: 'card' }, [
        h('div', { class: 'card-head' }, [h('h3', {}, ['客户端下发 · 每主机覆盖'])]),
        h('div', { class: 'muted' }, ['每台主机可单独覆盖 DNS/MTU/心跳/数据面/DNS 主机路由；修改 IP 后自动重签证书并下发。']),
        h('div', { class: 'table-wrap' }, [
          h('table', { class: 'tunnel-table' }, [
            h('thead', {}, [h('tr', {}, [h('th', {}, ['名称']), h('th', {}, ['IPv4']), h('th', {}, ['网络']), h('th', {}, ['覆盖参数']), h('th', {}, ['操作'])])]),
            h('tbody', {}, hostRows.length ? hostRows : [h('tr', {}, [h('td', { colspan: 5, class: 'muted' }, ['暂无客户端'])])])
          ])
        ])
      ])
    ]);
  }

  function tunnelClientsView() {
    var rows = state.tunnelClients.map(function (c) {
      return h('tr', {}, [
        h('td', { class: 'tunnel-name' }, [c.name || '']),
        h('td', {}, [c.ipv4 || '—']),
        h('td', {}, [c.ipv6 || '—']),
        h('td', { class: 'tunnel-wrap' }, [tunnelNetName(c.network_id)]),
        h('td', { class: 'tunnel-wrap' }, [tunnelClientSummary(c)]),
        h('td', {}, [c.status || '—']),
        h('td', {}, [h('div', { class: 'tunnel-actions' }, [
          h('button', { class: 'btn sm primary', onclick: function () { tunnelOpenClientEdit(c); } }, ['编辑']),
          h('button', { class: 'btn sm', onclick: function () { tunnelGetToken(c.id, c.name); } }, ['安装命令']),
          h('button', { class: 'btn sm', onclick: function () { tunnelRenewCert(c.id); } }, ['续期']),
          h('button', { class: 'btn sm', onclick: function () { tunnelRevokeCert(c.id); } }, ['吊销']),
          h('button', { class: 'btn sm danger', onclick: function () { tunnelDelClient(c.id); } }, ['删除'])
        ])])
      ]);
    });
    return h('div', { class: 'card' }, [
      h('div', { class: 'card-head' }, [
        h('h3', {}, ['客户端']),
        h('button', { class: 'btn primary', onclick: tunnelOpenClientCreate }, ['新建客户端'])
      ]),
      h('div', { class: 'muted' }, ['每台主机可单独配置 DNS/MTU/心跳/数据面；修改 IP 后自动重签证书并下发，客户端无需手工改文件。']),
      h('div', { class: 'table-wrap' }, [
        h('table', { class: 'tunnel-table' }, [
          h('thead', {}, [h('tr', {}, [h('th', {}, ['名称']), h('th', {}, ['IPv4']), h('th', {}, ['IPv6']), h('th', {}, ['网络']), h('th', {}, ['客户端参数']), h('th', {}, ['状态']), h('th', {}, ['操作'])])]),
          h('tbody', {}, rows.length ? rows : [h('tr', {}, [h('td', { colspan: 7, class: 'muted' }, ['暂无客户端'])])])
        ])
      ])
    ]);
  }

  function tunnelOpenClientCreate() {
    if (!state.tunnelNetworks.length) {
      tunnelSetMsg(false, '请先创建网络');
      render();
      return;
    }
    var net = tunnelNetSelect(state.tunnelNetworks[0].id);
    var name = tunnelInput({ placeholder: '名称' });
    var ipv4 = tunnelInput({ placeholder: 'IPv4（留空自动分配）' });
    var ipv6 = tunnelInput({ placeholder: 'IPv6（留空自动分配）' });
    var groups = tunnelInput({ placeholder: 'Nebula 分组（逗号分隔，可选）' });
    var subnets = tunnelInput({ placeholder: '额外 unsafe 子网（逗号分隔，可选）' });
    var cs = tunnelClientSettingsFields({});
    tunnelFormModal({
      title: '新建客户端',
      fields: [
        { label: '所属网络', input: net },
        { label: '名称', input: name },
        { label: 'IPv4', input: ipv4, hint: '留空自动从网络网段分配。' },
        { label: 'IPv6', input: ipv6 },
        { label: '分组', input: groups },
        { label: '子网', input: subnets }
      ].concat(cs.fields),
      submitText: '创建客户端',
      focus: name,
      onSubmit: function () {
        return api('/api/clients', {
          method: 'POST',
          body: JSON.stringify({
            network_id: Number(net.value), name: name.value.trim(),
            ipv4: ipv4.value.trim(), ipv6: ipv6.value.trim(),
            groups: groups.value.trim(), subnets: subnets.value.trim(),
            client_settings: cs.read()
          })
        }).then(function (d) {
          var cmd = (d && d.install_command) || '';
          tunnelSetMsg(true, '客户端已创建' + (cmd ? '，安装命令已复制' : ''));
          if (cmd && navigator.clipboard) { navigator.clipboard.writeText(cmd).catch(function () {}); }
          tunnelShowScript((d && d.client && d.client.name) || name.value.trim(), d && d.install_scripts);
        });
      },
      after: function () { tunnelLoadAll().then(render); }
    });
  }

  function tunnelOpenClientEdit(c) {
    var name = tunnelInput({ value: c.name || '' });
    var ipv4 = tunnelInput({ value: c.ipv4 || '', placeholder: '留空则自动分配新地址' });
    var ipv6 = tunnelInput({ value: c.ipv6 || '' });
    var groups = tunnelInput({ value: c.groups || '' });
    var subnets = tunnelInput({ value: c.subnets || '' });
    var cs = tunnelClientSettingsFields(c.client_settings || {});
    tunnelFormModal({
      title: '编辑客户端 · ' + (c.name || ('#' + c.id)),
      fields: [
        { label: '名称', input: name },
        { label: 'IPv4', input: ipv4, hint: '修改后会重新签发证书并自动下发，无需手工操作客户端。' },
        { label: 'IPv6', input: ipv6 },
        { label: '分组', input: groups },
        { label: '子网', input: subnets }
      ].concat(cs.fields),
      submitText: '保存',
      focus: name,
      onSubmit: function () {
        return api('/api/clients/' + c.id, {
          method: 'PUT',
          body: JSON.stringify({
            name: name.value.trim(), ipv4: ipv4.value.trim(), ipv6: ipv6.value.trim(),
            groups: groups.value.trim(), subnets: subnets.value.trim(),
            client_settings: cs.read()
          })
        }).then(function () {
          tunnelSetMsg(true, '已保存，客户端下次心跳/刷新自动应用新配置');
        });
      },
      after: function () { tunnelLoadAll().then(render); }
    });
  }

  function tunnelOpenNetworkCreate() {
    var name = tunnelInput({ placeholder: '名称' });
    var cidr4 = tunnelInput({ placeholder: 'IPv4 CIDR，如 10.77.0.0/16' });
    var cidr6 = tunnelInput({ placeholder: 'IPv6 CIDR（可选）' });
    var gw4 = tunnelInput({ placeholder: 'IPv4 网关（可选）' });
    var gw6 = tunnelInput({ placeholder: 'IPv6 网关（可选）' });
    var dnsGw = tunnelInput({ placeholder: 'DNS 网关 overlay IP（可选，如 10.77.0.1）' });
    tunnelFormModal({
      title: '新建网络',
      fields: [
        { label: '名称', input: name },
        { label: 'IPv4 CIDR', input: cidr4 },
        { label: 'IPv6 CIDR', input: cidr6 },
        { label: 'IPv4 网关', input: gw4 },
        { label: 'IPv6 网关', input: gw6 },
        { label: 'DNS 网关（可选）', input: dnsGw, hint: '多网关场景下指定公网 DNS 主机路由的下一跳；留空自动选择。' }
      ],
      submitText: '创建网络',
      focus: name,
      onSubmit: function () {
        return api('/api/networks', {
          method: 'POST',
          body: JSON.stringify({ name: name.value.trim(), cidr4: cidr4.value.trim(), cidr6: cidr6.value.trim(), gateway4: gw4.value.trim(), gateway6: gw6.value.trim(), dns_gateway: dnsGw.value.trim() })
        }).then(function () { tunnelSetMsg(true, '网络已创建'); });
      },
      after: function () { tunnelLoadAll().then(render); }
    });
  }

  function tunnelOpenNetworkEdit(n) {
    api('/api/networks/' + n.id).then(function (d) {
      var nb = (d && d.nebula) || {};
      var cur = d || n;
      function numOpt(v) { return h('option', { value: String(v) }, [String(v)]); }
      var cipher = tunnelSelect([['', '默认 aes-256-gcm'], ['aes-256-gcm', 'aes-256-gcm'], ['chacha20-poly1305', 'chacha20-poly1305']], nb.cipher || '');
      var listenPort = tunnelInput({ type: 'number', value: nb.listen_port || '' });
      var lhInterval = tunnelInput({ type: 'number', value: nb.lighthouse_interval || '' });
      var punch = h('input', { type: 'checkbox', checked: !!nb.punch }, []);
      var punchRespond = h('input', { type: 'checkbox', checked: !!nb.punch_respond }, []);
      var punchDelay = tunnelInput({ value: nb.punch_delay || '' });
      var useRelays = h('input', { type: 'checkbox', checked: !!nb.use_relays }, []);
      var relays = tunnelInput({ value: (nb.relays || []).join(', ') });
      var tunDevice = tunnelInput({ value: nb.tun_device || '' });
      var tunDisabled = h('input', { type: 'checkbox', checked: !!nb.tun_disabled }, []);
      var prefRanges = tunnelInput({ value: (nb.preferred_ranges || []).join(', ') });
      var hsInterval = tunnelInput({ value: nb.handshake_try_interval || '' });
      var hsRetries = tunnelInput({ type: 'number', value: nb.handshake_retries || '' });
      var logLevel = tunnelSelect([['', '默认 info'], ['error', 'error'], ['warn', 'warn'], ['info', 'info'], ['debug', 'debug']], nb.log_level || '');
      var logFormat = tunnelSelect([['', '默认 text'], ['text', 'text'], ['json', 'json']], nb.log_format || '');
      var statsType = tunnelSelect([['', '关闭'], ['prometheus', 'prometheus'], ['graphite', 'graphite']], nb.stats_type || '');
      var statsListen = tunnelInput({ value: nb.stats_listen || '' });
      var dns = tunnelInput({ value: cur ? (cur.dns || '') : '', placeholder: '如 1.1.1.1,8.8.8.8；留空跟随全局' });
      var mtu = tunnelInput({ type: 'number', value: cur ? (cur.mtu || 1300) : 1300 });
      var gwOpts = [['', '自动选择（默认路由 > gateway 节点）']];
      state.tunnelServerNodes.forEach(function (sn) {
        var ip = sn.overlay_ip4 || sn.overlay_ip6 || '';
        if (String(sn.roles || '').indexOf('gateway') >= 0 && ip) {
          gwOpts.push([ip, (sn.name || 'gateway') + ' (' + ip + ')']);
        }
      });
      var curGw = (cur && cur.dns_gateway) || '';
      if (curGw && !gwOpts.some(function (o) { return o[0] === curGw; })) {
        gwOpts.push([curGw, curGw]);
      }
      var dnsGw = tunnelSelect(gwOpts, curGw);
      var egressMode = tunnelSelect([
        ['', '自动（按 DNS 路由开关）'],
        ['off', '关闭'],
        ['dns', '仅公网 DNS'],
        ['full', '全量公网出口']
      ], (cur && cur.egress_mode) || '');
      var egressExclude = tunnelInput({ value: (cur && cur.egress_exclude) || '', placeholder: '额外排除 CIDR，逗号分隔（可选）' });
      tunnelFormModal({
        title: '网络设置 · ' + (n.name || ('#' + n.id)),
        fields: [
          { label: 'DNS（网络级，客户端下发）', input: dns },
          { label: 'MTU（网络级）', input: mtu },
          { label: 'DNS 网关（overlay IP）', input: dnsGw, hint: '多网关场景下显式指定；留空自动选择。' },
          { label: '出口模式', input: egressMode, hint: '全量出口只下发未被排除的公网前缀，内网/控制面默认保留直连。' },
          { label: '全量出口排除网段', input: egressExclude, hint: '在内置内网/控制面排除策略之外追加，如 10.0.0.0/8,192.168.0.0/16。' },
          { label: '加密算法', input: cipher },
          { label: '监听端口', input: listenPort },
          { label: 'Lighthouse 间隔(s)', input: lhInterval },
          { label: 'NAT 打洞 punch', input: punch },
          { label: '响应打洞 punch_respond', input: punchRespond },
          { label: '打洞延迟 punch_delay', input: punchDelay },
          { label: '使用中继 use_relays', input: useRelays },
          { label: '中继地址 relays（逗号分隔）', input: relays },
          { label: 'TUN 设备', input: tunDevice },
          { label: '禁用 TUN（仅测试）', input: tunDisabled },
          { label: '优先网段 preferred_ranges', input: prefRanges },
          { label: '握手间隔', input: hsInterval },
          { label: '握手重试次数', input: hsRetries },
          { label: '日志级别', input: logLevel },
          { label: '日志格式', input: logFormat },
          { label: '统计类型', input: statsType },
          { label: '统计监听地址', input: statsListen }
        ],
        submitText: '保存网络设置',
        onSubmit: function () {
          return api('/api/networks/' + n.id, {
            method: 'PUT',
            body: JSON.stringify({
              dns: dns.value.trim(),
              mtu: Number(mtu.value || 0),
              dns_gateway: dnsGw.value,
              egress_mode: egressMode.value,
              egress_exclude: egressExclude.value.trim(),
              nebula: {
                cipher: cipher.value,
                listen_port: Number(listenPort.value || 0),
                lighthouse_interval: Number(lhInterval.value || 0),
                punch: punch.checked,
                punch_respond: punchRespond.checked,
                punch_delay: punchDelay.value,
                am_relay: !!nb.am_relay,
                use_relays: useRelays.checked,
                relays: tunnelNebulaList(relays.value),
                tun_device: tunDevice.value,
                tun_disabled: tunDisabled.checked,
                preferred_ranges: tunnelNebulaList(prefRanges.value),
                handshake_try_interval: hsInterval.value,
                handshake_retries: Number(hsRetries.value || 0),
                log_level: logLevel.value,
                log_format: logFormat.value,
                stats_type: statsType.value,
                stats_listen: statsListen.value
              }
            })
          }).then(function () { tunnelSetMsg(true, '网络/Nebula 设置已保存，客户端下次心跳自动拉取'); });
        },
        after: function () { tunnelLoadAll().then(render); }
      });
    }).catch(function (e) { tunnelSetMsg(false, e.message); render(); });
  }

  function tunnelNetworksView() {
    var rows = state.tunnelNetworks.map(function (n) {
      return h('tr', {}, [
        h('td', { class: 'tunnel-name' }, [n.name || '']),
        h('td', {}, [n.cidr4 || '']),
        h('td', {}, [n.cidr6 || '—']),
        h('td', {}, [String(n.mtu || '')]),
        h('td', {}, [h('div', { class: 'tunnel-actions' }, [
          h('button', { class: 'btn sm primary', onclick: function () { tunnelOpenNetworkEdit(n); } }, ['编辑']),
          h('button', { class: 'btn sm danger', onclick: function () { tunnelDelNetwork(n.id); } }, ['删除'])
        ])])
      ]);
    });
    return h('div', { class: 'card' }, [
      h('div', { class: 'card-head' }, [
        h('h3', {}, ['网络']),
        h('button', { class: 'btn primary', onclick: tunnelOpenNetworkCreate }, ['新建网络'])
      ]),
      h('div', { class: 'muted' }, ['网络级 Nebula 参数在每行「编辑」弹窗中配置；保存后该网络下客户端自动拉取。']),
      h('div', { class: 'table-wrap' }, [
        h('table', { class: 'tunnel-table' }, [
          h('thead', {}, [h('tr', {}, [h('th', {}, ['名称']), h('th', {}, ['IPv4']), h('th', {}, ['IPv6']), h('th', {}, ['MTU']), h('th', {}, ['操作'])])]),
          h('tbody', {}, rows.length ? rows : [h('tr', {}, [h('td', { colspan: 5, class: 'muted' }, ['暂无网络'])])])
        ])
      ])
    ]);
  }

  function tunnelOpenServerNodeCreate() {
    if (!state.tunnelNetworks.length) {
      tunnelSetMsg(false, '请先创建网络');
      render();
      return;
    }
    var net = tunnelNetSelect(state.tunnelNetworks[0].id);
    var name = tunnelInput({ placeholder: '名称' });
    var roles = tunnelInput({ placeholder: '角色，如 lighthouse,relay' });
    var region = tunnelInput({ placeholder: '区域（可选）' });
    var ip4 = tunnelInput({ placeholder: 'overlay IPv4（留空自动）' });
    var ip6 = tunnelInput({ placeholder: 'overlay IPv6（留空自动）' });
    var host = tunnelInput({ placeholder: '公网 IP / EIP 或域名' });
    var port = tunnelInput({ placeholder: '公网端口（安全组放通）', type: 'number' });
    tunnelFormModal({
      title: '新建服务端节点',
      fields: [
        { label: '所属网络', input: net },
        { label: '名称', input: name },
        { label: '角色', input: roles },
        { label: '区域', input: region },
        { label: 'overlay IPv4（隧道 IP）', input: ip4, hint: '留空自动分配；该地址会映射到下面的公网 IP。' },
        { label: 'overlay IPv6（隧道 IP）', input: ip6 },
        { label: '公网 IP / EIP', input: host, hint: '云服务器公网 IP/EIP 或域名；控制台生成“隧道 IP → 公网 endpoint”映射。' },
        { label: '公网端口（安全组放通）', input: port, hint: 'lighthouse/relay 常用 UDP 4242/6688；edge 为 443。' }
      ],
      submitText: '创建节点',
      focus: name,
      onSubmit: function () {
        return api('/api/server-nodes', {
          method: 'POST',
          body: JSON.stringify({ network_id: Number(net.value), name: name.value.trim(), roles: roles.value.trim(), region: region.value.trim(), overlay_ip4: ip4.value.trim(), overlay_ip6: ip6.value.trim(), public_host: host.value.trim(), public_port: Number(port.value || 0) })
        }).then(function () { tunnelSetMsg(true, '节点已创建'); });
      },
      after: function () { tunnelLoadAll().then(render); }
    });
  }

  function tunnelOpenServerNodeEdit(n) {
    var name = tunnelInput({ value: n.name || '' });
    var roles = tunnelInput({ value: n.roles || '' });
    var region = tunnelInput({ value: n.region || '' });
    var ip4 = tunnelInput({ value: n.overlay_ip4 || '' });
    var ip6 = tunnelInput({ value: n.overlay_ip6 || '' });
    var host = tunnelInput({ value: n.public_host || '' });
    var port = tunnelInput({ type: 'number', value: n.public_port || '' });
    tunnelFormModal({
      title: '编辑服务端节点 · ' + (n.name || ('#' + n.id)),
      fields: [
        { label: '名称', input: name },
        { label: '角色', input: roles },
        { label: '区域', input: region },
        { label: 'overlay IPv4（隧道 IP）', input: ip4 },
        { label: 'overlay IPv6（隧道 IP）', input: ip6 },
        { label: '公网 IP / EIP', input: host },
        { label: '公网端口（安全组放通）', input: port }
      ],
      submitText: '保存',
      focus: name,
      onSubmit: function () {
        return api('/api/server-nodes/' + n.id, {
          method: 'PUT',
          body: JSON.stringify({ name: name.value.trim(), roles: roles.value.trim(), region: region.value.trim(), overlay_ip4: ip4.value.trim(), overlay_ip6: ip6.value.trim(), public_host: host.value.trim(), public_port: Number(port.value || 0) })
        }).then(function () { tunnelSetMsg(true, '节点已保存'); });
      },
      after: function () { tunnelLoadAll().then(render); }
    });
  }

  function tunnelPublicEndpoint(n) {
    var host = n.public_host || '';
    if (host.indexOf(':') >= 0 && host.charAt(0) !== '[') { host = '[' + host + ']'; }
    return host + (n.public_port ? ':' + n.public_port : '');
  }

  function tunnelServerNodesView() {
    var rows = state.tunnelServerNodes.map(function (n) {
      return h('tr', {}, [
        h('td', { class: 'tunnel-name' }, [n.name || '']),
        h('td', { class: 'tunnel-wrap' }, [n.roles || '']),
        h('td', {}, [n.overlay_ip4 || '—']),
        h('td', { class: 'tunnel-wrap' }, [tunnelPublicEndpoint(n)]),
        h('td', { class: 'tunnel-wrap' }, [n.health || 'unknown']),
        h('td', {}, [h('div', { class: 'tunnel-actions' }, [
          h('button', { class: 'btn sm primary', onclick: function () { tunnelOpenServerNodeEdit(n); } }, ['编辑']),
          h('button', { class: 'btn sm danger', onclick: function () { tunnelDelServerNode(n.id); } }, ['删除'])
        ])])
      ]);
    });
    return h('div', { class: 'card' }, [
      h('div', { class: 'card-head' }, [
        h('h3', {}, ['服务端节点（lighthouse/relay/edge/gateway）']),
        h('button', { class: 'btn primary', onclick: tunnelOpenServerNodeCreate }, ['新建节点'])
      ]),
      h('div', { class: 'muted' }, ['gateway 节点安装 Agent 后会自动应用 DNS/全量出口 NAT；健康状态变化会自动切换并通知客户端。']),
      h('div', { class: 'table-wrap' }, [
        h('table', { class: 'tunnel-table' }, [
          h('thead', {}, [h('tr', {}, [h('th', {}, ['名称']), h('th', {}, ['角色']), h('th', {}, ['overlay IP']), h('th', {}, ['公网入口']), h('th', {}, ['健康']), h('th', {}, ['操作'])])]),
          h('tbody', {}, rows.length ? rows : [h('tr', {}, [h('td', { colspan: 6, class: 'muted' }, ['暂无节点'])])])
        ])
      ])
    ]);
  }

  function tunnelGatewaysText(route) {
    return (route.gateways || []).map(function (g) { return g.overlay_ip + ':' + (g.weight || 1); }).join(', ');
  }
  function tunnelParseGateways(text) {
    return String(text || '').split(',').map(function (s) {
      var parts = s.trim().split(':');
      if (!parts[0]) { return null; }
      return { overlay_ip: parts[0].trim(), weight: Number(parts[1] || 1), priority: 0 };
    }).filter(function (g) { return g && g.overlay_ip; });
  }
  function tunnelRouteFields(route) {
    var cidr = tunnelInput({ placeholder: 'CIDR，如 10.8.1.0/24', value: route ? (route.cidr || '') : '' });
    var gws = tunnelInput({ placeholder: '网关 ip:weight,ip:weight', value: route ? tunnelGatewaysText(route) : '' });
    var mode = tunnelSelect([['active_active', 'active_active'], ['active_passive', 'active_passive']], route ? (route.mode || 'active_active') : 'active_active');
    var mtu = tunnelInput({ type: 'number', value: route ? (route.mtu || 1300) : 1300 });
    return {
      fields: [
        { label: 'CIDR', input: cidr },
        { label: '网关', input: gws, hint: '格式 ip:weight，多个用逗号分隔。' },
        { label: '模式', input: mode },
        { label: 'MTU', input: mtu }
      ],
      read: function () { return { cidr: cidr.value.trim(), mtu: Number(mtu.value || 1300), mode: mode.value, gateways: tunnelParseGateways(gws.value) }; }
    };
  }
  function tunnelOpenRouteCreate() {
    if (!state.tunnelRouteNetwork) {
      tunnelSetMsg(false, '请先选择网络');
      render();
      return;
    }
    var f = tunnelRouteFields(null);
    tunnelFormModal({
      title: '新建不安全路由',
      fields: f.fields,
      submitText: '创建路由',
      onSubmit: function () {
        return api('/api/networks/' + state.tunnelRouteNetwork + '/routes', { method: 'POST', body: JSON.stringify(f.read()) })
          .then(function () { tunnelSetMsg(true, '路由已创建'); });
      },
      after: function () { tunnelLoadRoutes().then(render); }
    });
  }
  function tunnelOpenRouteEdit(rt) {
    var f = tunnelRouteFields(rt);
    tunnelFormModal({
      title: '编辑路由 · ' + (rt.cidr || ('#' + rt.id)),
      fields: f.fields,
      submitText: '保存',
      onSubmit: function () {
        return api('/api/routes/' + rt.id, { method: 'PUT', body: JSON.stringify(f.read()) })
          .then(function () { tunnelSetMsg(true, '路由已保存'); });
      },
      after: function () { tunnelLoadRoutes().then(render); }
    });
  }

  function tunnelRoutesView() {
    var netSel = tunnelNetSelect(state.tunnelRouteNetwork, function () {
      state.tunnelRouteNetwork = Number(netSel.value);
      tunnelLoadRoutes().then(render);
    });
    var rows = state.tunnelRoutes.map(function (rt) {
      var gws = tunnelGatewaysText(rt);
      return h('tr', {}, [
        h('td', { class: 'tunnel-name' }, [rt.cidr || '']),
        h('td', {}, [rt.mode || '']),
        h('td', { class: 'tunnel-wrap' }, [gws || '—']),
        h('td', {}, [h('div', { class: 'tunnel-actions' }, [
          h('button', { class: 'btn sm primary', onclick: function () { tunnelOpenRouteEdit(rt); } }, ['编辑']),
          h('button', { class: 'btn sm danger', onclick: function () { tunnelDelRoute(rt.id); } }, ['删除'])
        ])])
      ]);
    });
    return h('div', { class: 'card' }, [
      h('div', { class: 'card-head' }, [
        h('h3', {}, ['不安全路由']),
        h('button', { class: 'btn primary', onclick: tunnelOpenRouteCreate }, ['新建路由'])
      ]),
      field('所属网络', netSel),
      h('div', { class: 'table-wrap' }, [
        h('table', { class: 'tunnel-table' }, [
          h('thead', {}, [h('tr', {}, [h('th', {}, ['CIDR']), h('th', {}, ['模式']), h('th', {}, ['网关(权重)']), h('th', {}, ['操作'])])]),
          h('tbody', {}, rows.length ? rows : [h('tr', {}, [h('td', { colspan: 4, class: 'muted' }, ['暂无路由'])])])
        ])
      ])
    ]);
  }

  function tunnelEdgeFields(s) {
    var net = tunnelNetSelect(s ? s.network_id : (state.tunnelNetworks[0] ? state.tunnelNetworks[0].id : 0));
    var name = tunnelInput({ placeholder: '名称', value: s ? (s.name || '') : '' });
    var proto = tunnelSelect([['http', 'http'], ['tcp', 'tcp']], s ? (s.protocol || 'http') : 'http');
    var host = tunnelInput({ placeholder: '域名（http），如 nas.example.com', value: s ? (s.host || '') : '' });
    var pubPort = tunnelInput({ placeholder: '公网端口（tcp）', type: 'number', value: s ? (s.public_port || '') : '' });
    var target = tunnelInput({ placeholder: '目标，如 10.77.0.2:5000', value: s ? (s.target || '') : '' });
    return {
      fields: [
        { label: '所属网络', input: net }, { label: '名称', input: name }, { label: '协议', input: proto },
        { label: '域名', input: host }, { label: '公网端口', input: pubPort }, { label: '目标', input: target }
      ],
      read: function () {
        return { network_id: Number(net.value), name: name.value.trim(), host: host.value.trim(), target: target.value.trim(), protocol: proto.value, public_port: Number(pubPort.value || 0) };
      }
    };
  }
  function tunnelOpenEdgeCreate() {
    if (!state.tunnelNetworks.length) {
      tunnelSetMsg(false, '请先创建网络');
      render();
      return;
    }
    var f = tunnelEdgeFields(null);
    tunnelFormModal({
      title: '新建边缘服务',
      fields: f.fields,
      submitText: '创建服务',
      onSubmit: function () {
        return api('/api/edge-services', { method: 'POST', body: JSON.stringify(f.read()) })
          .then(function () { tunnelSetMsg(true, '服务已创建'); });
      },
      after: function () { tunnelLoadAll().then(render); }
    });
  }
  function tunnelOpenEdgeEdit(s) {
    var f = tunnelEdgeFields(s);
    tunnelFormModal({
      title: '编辑边缘服务 · ' + (s.name || ('#' + s.id)),
      fields: f.fields,
      submitText: '保存',
      onSubmit: function () {
        return api('/api/edge-services/' + s.id, { method: 'PUT', body: JSON.stringify(f.read()) })
          .then(function () { tunnelSetMsg(true, '服务已保存'); });
      },
      after: function () { tunnelLoadAll().then(render); }
    });
  }

  function tunnelEdgeServicesView() {
    var rows = state.tunnelEdgeServices.map(function (s) {
      return h('tr', {}, [
        h('td', { class: 'tunnel-name' }, [s.name || '']),
        h('td', { class: 'tunnel-wrap' }, [s.protocol === 'tcp' ? ':' + (s.public_port || '') : (s.host || '')]),
        h('td', { class: 'tunnel-wrap' }, [s.target || '']),
        h('td', {}, [s.protocol || '']),
        h('td', {}, [h('div', { class: 'tunnel-actions' }, [
          h('button', { class: 'btn sm primary', onclick: function () { tunnelOpenEdgeEdit(s); } }, ['编辑']),
          h('button', { class: 'btn sm danger', onclick: function () { tunnelDelEdgeService(s.id); } }, ['删除'])
        ])])
      ]);
    });
    return h('div', { class: 'card' }, [
      h('div', { class: 'card-head' }, [
        h('h3', {}, ['边缘服务（自定义域名 / TCP 端口）']),
        h('button', { class: 'btn primary', onclick: tunnelOpenEdgeCreate }, ['新建服务'])
      ]),
      h('div', { class: 'table-wrap' }, [
        h('table', { class: 'tunnel-table' }, [
          h('thead', {}, [h('tr', {}, [h('th', {}, ['名称']), h('th', {}, ['入口']), h('th', {}, ['目标']), h('th', {}, ['协议']), h('th', {}, ['操作'])])]),
          h('tbody', {}, rows.length ? rows : [h('tr', {}, [h('td', { colspan: 5, class: 'muted' }, ['暂无服务'])])])
        ])
      ])
    ]);
  }

  function tunnelShowScript(name, scripts) {
    if (!scripts) return;
    var old = document.getElementById('iflygo-install-script-modal');
    if (old) old.remove();
    var overlay = document.createElement('div');
    overlay.id = 'iflygo-install-script-modal';
    overlay.style.cssText = 'position:fixed;inset:0;z-index:2147483647;background:rgba(0,0,0,.55);display:flex;align-items:center;justify-content:center;padding:24px';
    var box = document.createElement('div');
    box.style.cssText = 'background:var(--panel-bg,#fff);color:var(--text-color,#111);border-radius:12px;max-width:920px;width:100%;max-height:88vh;display:flex;flex-direction:column;padding:16px;gap:10px;box-shadow:0 20px 60px rgba(0,0,0,.35)';
    var head = document.createElement('div');
    head.style.cssText = 'display:flex;justify-content:space-between;align-items:center;gap:8px';
    var title = document.createElement('strong');
    title.textContent = name + ' 接入脚本';
    var close = document.createElement('button');
    close.className = 'btn sm';
    close.textContent = '关闭';
    close.onclick = function () { overlay.remove(); };
    head.append(title, close);
    var select = document.createElement('select');
    select.className = 'input';
    [['linux', 'Linux'], ['darwin', 'macOS'], ['windows', 'Windows']].forEach(function (item) {
      var option = document.createElement('option');
      option.value = item[0];
      option.textContent = item[1];
      select.append(option);
    });
    var pre = document.createElement('pre');
    pre.className = 'tunnel-script';
    pre.style.cssText = 'white-space:pre-wrap;overflow:auto;max-height:55vh;margin:0';
    pre.textContent = scripts[select.value] || '';
    select.onchange = function () { pre.textContent = scripts[select.value] || ''; };
    var copy = document.createElement('button');
    copy.className = 'btn primary';
    copy.textContent = '复制脚本';
    copy.onclick = function () {
      if (navigator.clipboard) navigator.clipboard.writeText(pre.textContent).then(function () {
        copy.textContent = '已复制';
        setTimeout(function () { copy.textContent = '复制脚本'; }, 1500);
      });
    };
    box.append(head, select, pre, copy);
    overlay.append(box);
    document.body.append(overlay);
    overlay.addEventListener('click', function (event) { if (event.target === overlay) overlay.remove(); });
  }

  function tunnelGetToken(id, name) {
    api('/api/clients/' + id + '/enroll-token', { method: 'POST' })
      .then(function (d) {
        tunnelSetMsg(true, name + ' 安装命令：' + (d.install_command || ''));
        if (navigator.clipboard) { navigator.clipboard.writeText(d.install_command).catch(function () {}); }
        tunnelShowScript(name, d.install_scripts);
        render();
      })
      .catch(function (e) { tunnelSetMsg(false, e.message); render(); });
  }
  function tunnelRenewCert(id) {
    if (!window.confirm('确认续期该客户端证书？')) return;
    api('/api/clients/' + id + '/cert/renew', { method: 'POST' })
      .then(function () { tunnelSetMsg(true, '证书已续期'); render(); })
      .catch(function (e) { tunnelSetMsg(false, e.message); render(); });
  }
  function tunnelRevokeCert(id) {
    if (!window.confirm('确认吊销该客户端证书（加入 blocklist）？')) return;
    api('/api/clients/' + id + '/revoke', { method: 'POST' })
      .then(function () { tunnelSetMsg(true, '证书已吊销'); render(); })
      .catch(function (e) { tunnelSetMsg(false, e.message); render(); });
  }
  function tunnelDelClient(id) {
    if (!window.confirm('确认删除该客户端？')) return;
    api('/api/clients/' + id, { method: 'DELETE' }).then(tunnelReload).catch(function (e) { tunnelSetMsg(false, e.message); render(); });
  }
  function tunnelDelNetwork(id) {
    if (!window.confirm('确认删除该网络及其所有资源？')) return;
    api('/api/networks/' + id, { method: 'DELETE' }).then(tunnelReload).catch(function (e) { tunnelSetMsg(false, e.message); render(); });
  }
  function tunnelDelServerNode(id) {
    if (!window.confirm('确认删除该节点？')) return;
    api('/api/server-nodes/' + id, { method: 'DELETE' }).then(tunnelReload).catch(function (e) { tunnelSetMsg(false, e.message); render(); });
  }
  function tunnelDelRoute(id) {
    if (!window.confirm('确认删除该路由？')) return;
    api('/api/routes/' + id, { method: 'DELETE' }).then(function () { return tunnelLoadRoutes().then(render); }).catch(function (e) { tunnelSetMsg(false, e.message); render(); });
  }
  function tunnelDelEdgeService(id) {
    if (!window.confirm('确认删除该服务？')) return;
    api('/api/edge-services/' + id, { method: 'DELETE' }).then(tunnelReload).catch(function (e) { tunnelSetMsg(false, e.message); render(); });
  }
'''

# 导航下拉菜单（插入到「帮助」菜单前）
# ---------------------------------------------------------------------------
# CrossDesk 远程桌面集成视图
# ---------------------------------------------------------------------------
CROSSDESK_JS = r'''
  // ===== CrossDesk 远程桌面（inject_tunnel_frontend.py 注入）=====
  state.crossdesk = null;
  state.crossdeskLoading = false;
  state.crossdeskShowWeb = false;
  state.crossdeskDevices = [];
  state.crossdeskSessions = [];
  state.crossdeskAdminLoaded = false;
  state.crossdeskConnectDevice = '';
  state.crossdeskJoinTicket = '';
  state.crossdeskScript = '';
  state.crossdeskScriptOS = 'linux';
  state.crossdeskScriptBusy = false;

  function loadCrossDesk() {
    if (state.crossdeskLoading) return Promise.resolve();
    state.crossdeskLoading = true;
    return api('/api/crossdesk/status').then(function (d) {
      state.crossdesk = d || {};
      state.crossdeskLoading = false;
    }).catch(function (e) {
      state.crossdesk = { enabled: false, error: e.message };
      state.crossdeskLoading = false;
    });
  }

  function crossdeskGenScript() {
    state.crossdeskScriptBusy = true;
    render();
    api('/api/crossdesk/agent-script?os=' + encodeURIComponent(state.crossdeskScriptOS))
      .then(function (d) {
        state.crossdeskScriptBusy = false;
        state.crossdeskScript = (d && d.script) || '';
        render();
      })
      .catch(function (e) {
        state.crossdeskScriptBusy = false;
        tunnelSetMsg(false, e.message);
        render();
      });
  }

  function loadCrossDeskAdmin() {
    if (!state.crossdesk || !state.crossdesk.native_signaling) return Promise.resolve();
    return Promise.all([
      api('/api/crossdesk/devices').catch(function () { return []; }),
      api('/api/crossdesk/sessions').catch(function () { return []; })
    ]).then(function (r) {
      state.crossdeskDevices = r[0] || [];
      state.crossdeskSessions = r[1] || [];
    });
  }

  function crossdeskReloadAdmin() {
    state.crossdeskAdminLoaded = true;
    return loadCrossDeskAdmin().then(render);
  }

  function crossdeskDeleteDevice(id) {
    if (!window.confirm('确认删除设备 ' + id + '？')) return;
    api('/api/crossdesk/devices/' + encodeURIComponent(id), { method: 'DELETE' })
      .then(function () { tunnelSetMsg(true, '设备已删除'); return crossdeskReloadAdmin(); })
      .catch(function (e) { tunnelSetMsg(false, e.message); render(); });
  }

  function tunnelOpenDeskHub() {
    api('/api/crossdesk/devices').then(function (devices) {
      var ids = (devices || []).filter(function (x) { return x.kind === 'desktop'; })
        .slice(0, 9).map(function (x) { return x.device_id; });
      if (!ids.length) {
        tunnelSetMsg(false, '没有可用的桌面设备');
        render();
        return null;
      }
      return api('/api/crossdesk/deskhub/tickets', {
        method: 'POST', body: JSON.stringify({ device_ids: ids })
      });
    }).then(function (res) {
      if (!res || !res.items || !res.items.length) { return; }
      var cells = res.items.map(function (it) {
        return h('div', { class: 'deskhub-cell' }, [
          h('div', { class: 'deskhub-head' }, [
            h('strong', {}, [it.device_id]),
            h('a', { class: 'btn sm ghost', href: it.join_url, target: '_blank', rel: 'noopener noreferrer' }, ['独立窗口'])
          ]),
          h('iframe', {
            class: 'deskhub-frame', src: it.join_url,
            allow: 'clipboard-read; clipboard-write; microphone; fullscreen',
            allowfullscreen: 'allowfullscreen'
          })
        ]);
      });
      var close = h('button', { class: 'btn ghost', type: 'button' }, ['关闭桌面墙']);
      var mask = h('div', { class: 'modal-mask', onclick: function (e) { if (e.target === mask) { tunnelCloseModal(mask); } } }, [
        h('div', { class: 'modal deskhub-modal' }, [
          h('div', { class: 'modal-head' }, [h('h3', {}, ['CrossDesk 桌面墙 · ' + cells.length + ' 台设备']), close]),
          h('div', { class: 'muted' }, ['每台设备为独立 Web 客户端会话；票据一次性，关闭后需重新打开。']),
          h('div', { class: 'deskhub-grid' }, cells)
        ])
      ]);
      close.onclick = function () { tunnelCloseModal(mask); };
      document.body.appendChild(mask);
    }).catch(function (e) { tunnelSetMsg(false, e.message); render(); });
  }

  function tunnelOpenCrossDeskUsers(dev) {
    var base = '/api/crossdesk/devices/' + encodeURIComponent(dev.device_id) + '/users';
    api(base).then(function (users) {
      var list = h('div', { class: 'crossdesk-user-list' }, []);
      var input = tunnelInput({ placeholder: 'iFlyGo 用户名' });
      var msg = h('div', { class: 'hint' }, []);
      function refresh() {
        api(base).then(function (us) {
          list.innerHTML = '';
          (us || []).forEach(function (u) {
            list.appendChild(h('div', { class: 'tag-picker-values' }, [
              h('span', {}, [u]),
              h('button', { class: 'btn sm danger', onclick: function () {
                api(base + '/' + encodeURIComponent(u), { method: 'DELETE' })
                  .then(function () { msg.textContent = '已移除 ' + u; refresh(); })
                  .catch(function (e) { msg.textContent = e.message; });
              } }, ['移除'])
            ]));
          });
          if (!us || !us.length) { list.appendChild(h('div', { class: 'muted' }, ['暂无授权用户'])); }
        }).catch(function (e) { msg.textContent = e.message; });
      }
      refresh();
      var add = h('button', { class: 'btn primary', onclick: function () {
        var u = input.value.trim();
        if (!u) { msg.textContent = '请输入用户名'; return; }
        api(base, { method: 'POST', body: JSON.stringify({ username: u }) })
          .then(function () { input.value = ''; msg.textContent = '已授权 ' + u; refresh(); })
          .catch(function (e) { msg.textContent = e.message; });
      } }, ['授权']);
      var close = h('button', { class: 'btn ghost', type: 'button' }, ['关闭']);
      var mask = h('div', { class: 'modal-mask', onclick: function (e) { if (e.target === mask) { tunnelCloseModal(mask); } } }, [
        h('div', { class: 'modal tunnel-modal' }, [
          h('div', { class: 'modal-head' }, [h('h3', {}, ['设备授权 · ' + dev.device_id]), close]),
          h('div', { class: 'muted' }, ['被授权用户可在设备列表点「连接」免密打开 Web 客户端。']),
          list,
          field('授权用户', input),
          msg,
          h('div', { class: 'toolbar' }, [add])
        ])
      ]);
      close.onclick = function () { tunnelCloseModal(mask); };
      document.body.appendChild(mask);
    }).catch(function (e) { tunnelSetMsg(false, e.message); render(); });
  }

  function crossdeskDisconnect(tid, uid) {
    api('/api/crossdesk/sessions/disconnect', {
      method: 'POST', body: JSON.stringify({ transmission_id: tid, user_id: uid })
    }).then(function () { tunnelSetMsg(true, '连接已断开'); return crossdeskReloadAdmin(); })
      .catch(function (e) { tunnelSetMsg(false, e.message); render(); });
  }

  function crossdeskView() {
    if (state.crossdesk === null) {
      loadCrossDesk().then(render);
    }
    var d = state.crossdesk || {};
    var enabled = !!d.enabled;
    var native = !!d.native_signaling;
    var webQuery = [];
    if (state.crossdeskConnectDevice) { webQuery.push('device_id=' + encodeURIComponent(state.crossdeskConnectDevice)); }
    if (state.crossdeskJoinTicket) { webQuery.push('join_ticket=' + encodeURIComponent(state.crossdeskJoinTicket)); }
    var web = native ? ('/crossdesk/web/' + (webQuery.length ? '?' + webQuery.join('&') : '')) : (d.web_url || 'https://web.crossdesk.cn');
    if (enabled && native && !state.crossdeskAdminLoaded) {
      state.crossdeskAdminLoaded = true;
      loadCrossDeskAdmin().then(render);
    }
    var dl = d.download_url || 'https://github.com/kunkundi/crossdesk/releases/latest';
    var server = d.server_url || '';
    var signal = d.signal_url || '';
    var admin = (!native && server) ? server.replace(/\/+$/, '') + '/admin' : '';

    var statusRows = [
      ['集成状态', enabled ? '已启用' : '未启用'],
      ['信令方式', native ? 'iFlyGo 原生 Go 信令' : '外部 CrossDesk Server'],
      ['信令地址', signal || server || '未配置'],
      ['服务地址', server || '未配置'],
      ['连通性', d.reachable ? ('正常 · ' + (d.latency_ms || 0) + 'ms') : (d.error || '未检测')],
      ['Web 客户端', web],
      ['客户端下载', dl]
    ].map(function (r) {
      return h('tr', {}, [h('td', {}, [r[0]]), h('td', { class: 'tunnel-wrap' }, [String(r[1])])]);
    });

    var actions = [];
    if (web) actions.push(h('a', { class: 'btn primary', href: web, target: '_blank', rel: 'noopener noreferrer' }, ['打开 Web 客户端']));
    if (dl) actions.push(h('a', { class: 'btn', href: dl, target: '_blank', rel: 'noopener noreferrer' }, ['下载桌面/移动客户端']));
    if (admin) actions.push(h('a', { class: 'btn', href: admin, target: '_blank', rel: 'noopener noreferrer' }, ['服务端管理后台']));
    if (native) { actions.push(h('button', { class: 'btn', onclick: tunnelOpenDeskHub }, ['桌面墙'])); }
    actions.push(h('button', { class: 'btn ghost', onclick: function () { switchView('settings'); } }, ['前往设置']));

    var body = [
      h('div', { class: 'muted' }, ['CrossDesk 提供跨平台远程桌面、Web 客户端、桌面墙、文件传输、音频、CLI/MCP、可信设备与自托管信令。iFlyGo 负责服务端部署入口、状态检查与统一导航。']),
      h('div', { class: 'card' }, [
        h('div', { class: 'card-head' }, [h('h3', {}, ['CrossDesk 服务状态']), h('div', { class: 'toolbar' }, actions)]),
        h('div', { class: 'table-wrap' }, [
          h('table', { class: 'tunnel-table' }, [
            h('thead', {}, [h('tr', {}, [h('th', {}, ['项目']), h('th', {}, ['当前值'])])]),
            h('tbody', {}, statusRows)
          ])
        ]),
        !enabled ? h('div', { class: 'err field' }, ['尚未启用：请在「设置 → 远程桌面（CrossDesk）」填写服务地址并开启。']) : null
      ]),
      h('div', { class: 'card' }, [
        h('div', { class: 'card-head' }, [
          h('h3', {}, ['浏览器远控（Web 客户端）']),
          h('button', { class: 'btn', onclick: function () { state.crossdeskShowWeb = !state.crossdeskShowWeb; render(); } }, [state.crossdeskShowWeb ? '收起 Web 客户端' : '在页面内打开']),
          h('a', { class: 'btn ghost', href: web, target: '_blank', rel: 'noopener noreferrer' }, ['新窗口打开'])
        ]),
        h('div', { class: 'muted' }, ['Web 客户端需要浏览器信任 CrossDesk Server 的 WSS 证书；自签证书请先导入根证书。']),
        state.crossdeskShowWeb ? h('iframe', {
          class: 'crossdesk-frame', src: web, allow: 'clipboard-read; clipboard-write; microphone; fullscreen',
          allowfullscreen: 'allowfullscreen', referrerpolicy: 'no-referrer'
        }) : null
      ]),
      h('div', { class: 'card' }, [
        h('div', { class: 'card-head' }, [h('h3', {}, ['主机端接入脚本（自动化）'])]),
        h('div', { class: 'form-row2' }, [
          h('select', { value: state.crossdeskScriptOS, onchange: function (e) { state.crossdeskScriptOS = e.target.value; } }, [
            h('option', { value: 'linux' }, ['Linux']),
            h('option', { value: 'darwin' }, ['macOS']),
            h('option', { value: 'windows' }, ['Windows'])
          ]),
          h('button', { class: 'btn primary', disabled: state.crossdeskScriptBusy ? 'disabled' : null, onclick: crossdeskGenScript }, [state.crossdeskScriptBusy ? '生成中…' : '生成接入脚本']),
          state.crossdeskScript ? h('button', {
            class: 'btn', onclick: function () {
              if (navigator.clipboard) navigator.clipboard.writeText(state.crossdeskScript).then(function () { tunnelSetMsg(true, '接入脚本已复制'); render(); });
            }
          }, ['复制脚本']) : null
        ]),
        state.crossdeskScript
          ? h('pre', { class: 'tunnel-script', readonly: 'readonly' }, [state.crossdeskScript])
          : h('div', { class: 'muted' }, ['脚本包含二进制下载、设备自动注册、systemd/launchd/计划任务与客户端自动升级。'])
      ]),
      (native ? h('div', { class: 'card' }, [
        h('div', { class: 'card-head' }, [
          h('h3', {}, ['原生信令设备与会话']),
          h('button', { class: 'btn', onclick: crossdeskReloadAdmin }, ['刷新'])
        ]),
        h('div', { class: 'table-wrap' }, [
          h('table', { class: 'tunnel-table' }, [
            h('thead', {}, [h('tr', {}, [h('th', {}, ['设备']), h('th', {}, ['类型']), h('th', {}, ['在线']), h('th', {}, ['最近在线']), h('th', {}, ['操作'])])]),
            h('tbody', {}, (state.crossdeskDevices || []).map(function (x) {
              return h('tr', {}, [
                h('td', { class: 'tunnel-name' }, [x.device_id || '']),
                h('td', {}, [x.kind || '']),
                h('td', {}, [x.online ? '是' : '否']),
                h('td', { class: 'tunnel-wrap' }, [x.last_seen || '—']),
                h('td', {}, [h('div', { class: 'tunnel-actions' }, [
                  (x.kind === 'desktop' ? h('button', { class: 'btn sm', onclick: function () { tunnelOpenCrossDeskUsers(x); } }, ['授权']) : null),
                  (x.kind === 'desktop' ? h('button', { class: 'btn sm primary', onclick: function () {
                    state.crossdeskConnectDevice = x.device_id;
                    state.crossdeskJoinTicket = '';
                    state.crossdeskShowWeb = true;
                    api('/api/crossdesk/devices/' + encodeURIComponent(x.device_id) + '/join-ticket', { method: 'POST' })
                      .then(function (res) {
                        state.crossdeskJoinTicket = res.join_ticket || '';
                        tunnelSetMsg(true, '已生成一次性连接票据（60 秒有效）');
                        render();
                        setTimeout(function () { state.crossdeskJoinTicket = ''; }, 3000);
                      })
                      .catch(function (e) {
                        tunnelSetMsg(false, e.message);
                        render();
                      });
                  } }, ['连接']) : null),
                  h('button', { class: 'btn sm danger', onclick: function () { crossdeskDeleteDevice(x.device_id); } }, ['删除'])
                ])])
              ]);
            }).concat((state.crossdeskDevices || []).length ? [] : [h('tr', {}, [h('td', { colspan: 5, class: 'muted' }, ['暂无原生设备'])])]))
          ])
        ]),
        h('div', { class: 'table-wrap', style: 'margin-top:10px' }, [
          h('table', { class: 'tunnel-table' }, [
            h('thead', {}, [h('tr', {}, [h('th', {}, ['会话']), h('th', {}, ['Host']), h('th', {}, ['Guest']), h('th', {}, ['操作'])])]),
            h('tbody', {}, (state.crossdeskSessions || []).flatMap(function (s) {
              var rows = [h('tr', {}, [
                h('td', { class: 'tunnel-name' }, [s.transmission_id || '']),
                h('td', {}, [s.host || '']),
                h('td', {}, ['—']),
                h('td', {}, [h('button', { class: 'btn sm danger', onclick: function () { crossdeskDisconnect(s.transmission_id, s.host); } }, ['断开 Host'])])
              ])];
              (s.guests || []).forEach(function (g) {
                rows.push(h('tr', {}, [
                  h('td', {}, [s.transmission_id || '']),
                  h('td', {}, [s.host || '']),
                  h('td', {}, [g]),
                  h('td', {}, [h('button', { class: 'btn sm danger', onclick: function () { crossdeskDisconnect(s.transmission_id, g); } }, ['断开 Guest'])])
                ]));
              });
              return rows;
            }).concat((state.crossdeskSessions || []).length ? [] : [h('tr', {}, [h('td', { colspan: 4, class: 'muted' }, ['暂无活动会话'])])]))
          ])
        ])
      ]) : null),
      h('div', { class: 'card' }, [
        h('div', { class: 'card-head' }, [h('h3', {}, ['支持的 CrossDesk 功能'])]),
        h('div', { class: 'crossdesk-features' }, [
          'Windows / macOS / Linux 桌面互控，浏览器、iOS、Android、鸿蒙客户端访问',
          '局域网 IP 直连（IP:端口 + 六位密码），无云信令也可用',
          '桌面墙 DeskHub：多设备预览、分组、放大、群控、批量文件分发',
          'H.264/AV1、硬件编解码、远端音频、多显示器、剪贴板、文本/文件传输',
          'CLI 终端主控（ANSI/Kitty/Sixel）与 Agent/MCP 远程操作',
          '可信设备配对、自托管信令 + TURN、SRTP 媒体加密',
          'Windows 登录前远控、Linux 无头运行',
          '纯 Go 静态主机端 Agent：屏幕采集 + 键鼠注入 + 文本剪贴板 + 画质协商 + 多显示器 + 受限文件传输 + ADPCM/PCM 音频 + WebRTC VP8/H.264 视频 + 麦克风回传 + Wayland 抓屏命令'
        ].map(function (x) { return h('div', { class: 'crossdesk-feature' }, ['• ' + x]); }))
      ]),
      h('div', { class: 'card' }, [
        h('div', { class: 'card-head' }, [h('h3', {}, ['自托管部署提示'])]),
        h('div', { class: 'muted' }, ['部署 CrossDesk Server + Coturn 后，在两端桌面/移动客户端填写同一服务地址与信令端口。']),
        h('pre', { class: 'tunnel-script', readonly: 'readonly' }, [
          native ? ('# 原生 Go 信令已启用\n' +
            'Signaling URL: ' + (signal || 'wss://<iflygo-host>/crossdesk/signal') + '\n' +
            'TURN: 由「设置 → 远程桌面（CrossDesk）」下发\n' +
            'Web: ' + web + '\n' +
            '主机端（纯 Go，CGO_ENABLED=0）:\n' +
            'iflygo-client crossdesk host --server ' + location.origin + '\n' +
            '首次运行自动注册并保存设备密钥；Linux 需 X11 会话，Windows/macOS 需屏幕录制/辅助功能权限。\n' +
            '注意：官方 Web 客户端需用 crossdesk-web-client 配置该 signalingUrl。')
          : ('# 外部 CrossDesk Server + Coturn\n' +
            'cd deploy/docker/crossdesk && cp .env.example .env && docker compose up -d\n\n' +
            '# 客户端自托管配置：\n' +
            'Server: ' + (server || 'https://your-server:9099') + '\n' +
            'Signal Port: 9099\n' +
            'Web: ' + web)
        ])
      ])
    ];
    return h('div', {}, body);
  }
'''

# ---------------------------------------------------------------------------
# DDNSTO 远程访问 + Liaison 远程管理套件视图 JS 片段
# ---------------------------------------------------------------------------
REMOTE_JS = r'''
  // ===== DDNSTO 远程访问 + Liaison 远程管理（inject_tunnel_frontend.py 注入）=====
  state.ddnsto = [];
  state.ddnstoClients = [];
  state.ddnstoLoading = false;
  state.liaisonSection = 'files';
  state.liaisonFiles = [];
  state.liaisonFilesPath = '/tmp';
  state.liaisonFileContent = '';
  state.liaisonDB = [];
  state.liaisonDBQuery = '';
  state.liaisonDBResult = null;
  state.liaisonPolicies = [];
  state.liaisonLLMModels = null;
  state.liaisonLLMChat = '';
  state.liaisonLLMReply = '';
  state.remoteMsg = '';
  state.remoteOk = false;
  state.remoteLoaded = {};

  function remoteSetMsg(ok, text) { state.remoteMsg = text || ''; state.remoteOk = !!ok; }
  function remoteMsgEl() {
    if (!state.remoteMsg) return null;
    return h('div', { class: state.remoteOk ? 'hint' : 'err field', role: 'alert' }, [state.remoteMsg]);
  }

  // ---------- DDNSTO ----------
  function loadDDNSTO() {
    state.ddnstoLoading = true;
    return Promise.all([
      api('/api/ddnsto/access').catch(function () { return []; }),
      api('/api/clients').catch(function () { return []; })
    ]).then(function (r) {
      state.ddnsto = r[0] || [];
      state.ddnstoClients = r[1] || [];
      state.ddnstoLoading = false;
    });
  }
  function ddnstoView() {
    var rows = state.ddnsto.map(function (a) {
      return h('tr', {}, [
        h('td', {}, [a.name || '']),
        h('td', {}, [a.host || '']),
        h('td', {}, [a.target || '']),
        h('td', {}, [a.protocol || '']),
        h('td', {}, [a.enabled ? '启用' : '停用']),
        h('td', {}, [h('button', { class: 'btn sm danger', onclick: function () { ddnstoDel(a.id); } }, ['删除'])])
      ]);
    });
    var clientSel = h('select', { value: state.ddnstoClients.length ? state.ddnstoClients[state.ddnstoClients.length - 1].id : '' }, state.ddnstoClients.map(function (c) {
      return h('option', { value: c.id }, [c.name + ' (' + (c.ipv4 || '未分配') + ')']);
    }));
    var port = h('input', { placeholder: '目标端口，如 5000', type: 'number' }, []);
    var proto = h('select', {}, [h('option', { value: 'http' }, ['http']), h('option', { value: 'tcp' }, ['tcp'])]);
    var create = h('button', { class: 'btn primary', onclick: function () {
      api('/api/ddnsto/access', { method: 'POST', body: JSON.stringify({ client_id: Number(clientSel.value), port: Number(port.value || 80), protocol: proto.value }) })
        .then(function (a) { remoteSetMsg(true, '已开通远程访问：' + a.host); return loadDDNSTO().then(render); })
        .catch(function (e) { remoteSetMsg(false, e.message); render(); });
    } }, ['开通远程访问']);
    return h('div', { class: 'card' }, [
      h('div', { class: 'card-head' }, [h('h3', {}, ['远程访问（DDNSTO）'])]),
      h('div', { class: 'muted' }, ['给客户端自动分配子域名，通过 edge 数据面反向代理到 overlay 目标（无带宽套餐限制）。']),
      h('div', { class: 'table-wrap' }, [
        h('table', {}, [
          h('thead', {}, [h('tr', {}, [h('th', {}, ['名称']), h('th', {}, ['子域名']), h('th', {}, ['目标']), h('th', {}, ['协议']), h('th', {}, ['状态']), h('th', {}, ['操作'])])]),
          h('tbody', {}, rows)
        ])
      ]),
      field('客户端', clientSel), field('目标端口', port), field('协议', proto), create
    ]);
  }
  function ddnstoDel(id) {
    if (!window.confirm('确认删除该远程访问？')) return;
    api('/api/ddnsto/access/' + id, { method: 'DELETE' }).then(function () { remoteSetMsg(true, '已删除'); return loadDDNSTO().then(render); }).catch(function (e) { remoteSetMsg(false, e.message); render(); });
  }

  // ---------- Liaison ----------
  function loadLiaison() {
    var jobs = [];
    if (state.liaisonSection === 'files') {
      jobs.push(api('/api/liaison/files?path=' + encodeURIComponent(state.liaisonFilesPath)).then(function (d) { state.liaisonFiles = d || []; }).catch(function () { state.liaisonFiles = []; }));
    }
    if (state.liaisonSection === 'db') {
      jobs.push(api('/api/liaison/db/connections').then(function (d) { state.liaisonDB = d || []; }).catch(function () { state.liaisonDB = []; }));
    }
    if (state.liaisonSection === 'policies') {
      jobs.push(api('/api/liaison/policies').then(function (d) { state.liaisonPolicies = (d && d.policies) || []; }).catch(function () { state.liaisonPolicies = []; }));
    }
    if (state.liaisonSection === 'llm') {
      jobs.push(api('/api/liaison/llm/models').then(function (d) { state.liaisonLLMModels = d || null; }).catch(function () { state.liaisonLLMModels = null; }));
    }
    return Promise.all(jobs);
  }
  function liaisonView() {
    if (!state.remoteLoaded[state.liaisonSection]) {
      state.remoteLoaded[state.liaisonSection] = true;
      loadLiaison().then(render);
    }
    var body;
    switch (state.liaisonSection) {
      case 'db': body = liaisonDBView(); break;
      case 'llm': body = liaisonLLMView(); break;
      case 'policies': body = liaisonPoliciesView(); break;
      case 'ssh': body = liaisonSSHView(); break;
      case 'vnc': body = liaisonVNCView(); break;
      case 'rdp': body = liaisonRDPView(); break;
      default: body = liaisonFilesView();
    }
    return h('div', {}, [
      h('div', { class: 'muted' }, ['远程管理套件（受 Casbin RBAC 鉴权）：文件管理 / 数据库 / LLM 对话 / 策略管理 / Web SSH。']),
      remoteMsgEl(), body
    ]);
  }
  function liaisonFilesView() {
    var rows = state.liaisonFiles.map(function (f) {
      var name = f.dir ? f.name + '/' : f.name;
      var onclick = f.dir
        ? function () { state.liaisonFilesPath = f.path; state.liaisonFiles = []; state.remoteLoaded.files = false; loadLiaison().then(render); }
        : function () { state.liaisonFileContent = ''; api('/api/liaison/files/content?path=' + encodeURIComponent(f.path)).then(function (d) { state.liaisonFileContent = d || ''; render(); }).catch(function (e) { remoteSetMsg(false, e.message); render(); }); };
      return h('tr', {}, [h('td', {}, [h('a', { href: '#', onclick: onclick }, [name])]), h('td', {}, [f.dir ? '目录' : String(f.size)]), h('td', {}, [f.mtime ? new Date(f.mtime * 1000).toLocaleString() : ''])]);
    });
    var up = h('button', { class: 'btn sm', onclick: function () {
      var p = state.liaisonFilesPath.replace(/\/+$/, '').split('/');
      p.pop();
      state.liaisonFilesPath = p.join('/') || '/';
      state.liaisonFiles = []; state.remoteLoaded.files = false; loadLiaison().then(render);
    } }, ['上一级']);
    var pathEl = h('input', { value: state.liaisonFilesPath, onchange: function () { state.liaisonFilesPath = pathEl.value || '/'; state.liaisonFiles = []; state.remoteLoaded.files = false; loadLiaison().then(render); } }, []);
    return h('div', { class: 'card' }, [
      h('div', { class: 'card-head' }, [h('h3', {}, ['文件管理'])]),
      h('div', { class: 'form-row2' }, [up, pathEl]),
      h('div', { class: 'table-wrap' }, [h('table', {}, [h('thead', {}, [h('tr', {}, [h('th', {}, ['名称']), h('th', {}, ['大小']), h('th', {}, ['修改时间'])])]), h('tbody', {}, rows)])]),
      state.liaisonFileContent !== '' ? h('pre', { class: 'file-content' }, [state.liaisonFileContent]) : null
    ]);
  }
  function liaisonDBView() {
    var rows = state.liaisonDB.map(function (c) {
      return h('tr', {}, [h('td', {}, [c.name || '']), h('td', {}, [c.driver || '']), h('td', {}, [c.dsn || '']), h('td', {}, [h('button', { class: 'btn sm danger', onclick: function () { liaisonDBDel(c.id); } }, ['删除'])])]);
    });
    var name = h('input', { placeholder: '名称' }, []);
    var driver = h('select', {}, [h('option', { value: 'postgres' }, ['postgres']), h('option', { value: 'sqlite' }, ['sqlite'])]);
    var dsn = h('input', { placeholder: 'DSN，如 file:/path/to.db 或 postgresql://...' }, []);
    var add = h('button', { class: 'btn primary', onclick: function () {
      api('/api/liaison/db/connections', { method: 'POST', body: JSON.stringify({ name: name.value, driver: driver.value, dsn: dsn.value }) })
        .then(function () { remoteSetMsg(true, '连接已添加'); state.liaisonDB = []; state.remoteLoaded.db = false; return loadLiaison().then(render); })
        .catch(function (e) { remoteSetMsg(false, e.message); render(); });
    } }, ['添加连接']);
    var connSel = h('select', {}, state.liaisonDB.map(function (c) { return h('option', { value: c.id }, [c.name]); }));
    var sql = h('textarea', { placeholder: 'SELECT ...' }, []);
    var run = h('button', { class: 'btn primary', onclick: function () {
      api('/api/liaison/db/query', { method: 'POST', body: JSON.stringify({ connection_id: Number(connSel.value), sql: sql.value }) })
        .then(function (d) { state.liaisonDBResult = d; remoteSetMsg(true, '查询完成（' + d.elapsed_ms + 'ms）'); render(); })
        .catch(function (e) { remoteSetMsg(false, e.message); render(); });
    } }, ['执行查询']);
    var resultEl = null;
    if (state.liaisonDBResult) {
      var r = state.liaisonDBResult;
      resultEl = h('div', { class: 'table-wrap' }, [h('table', {}, [
        h('thead', {}, [h('tr', {}, (r.columns || []).map(function (c) { return h('th', {}, [c]); }))]),
        h('tbody', {}, (r.rows || []).map(function (row) { return h('tr', {}, row.map(function (v) { return h('td', {}, [v == null ? 'NULL' : String(v)]); })); }))
      ])]);
    }
    return h('div', { class: 'card' }, [
      h('div', { class: 'card-head' }, [h('h3', {}, ['Web 数据库'])]),
      h('div', { class: 'table-wrap' }, [h('table', {}, [h('thead', {}, [h('tr', {}, [h('th', {}, ['名称']), h('th', {}, ['驱动']), h('th', {}, ['DSN']), h('th', {}, ['操作'])])]), h('tbody', {}, rows)])]),
      field('名称', name), field('驱动', driver), field('DSN', dsn), add,
      field('连接', connSel), field('SQL', sql), run, resultEl
    ]);
  }
  function liaisonDBDel(id) {
    if (!window.confirm('确认删除该连接？')) return;
    api('/api/liaison/db/connections/' + id, { method: 'DELETE' }).then(function () { state.liaisonDB = []; state.remoteLoaded.db = false; return loadLiaison().then(render); }).catch(function (e) { remoteSetMsg(false, e.message); render(); });
  }
  function liaisonLLMView() {
    var chat = h('textarea', { placeholder: '输入消息…' }, []);
    var send = h('button', { class: 'btn primary', onclick: function () {
      api('/api/liaison/llm/chat', { method: 'POST', body: JSON.stringify({ messages: [{ role: 'user', content: chat.value }] }) })
        .then(function (d) { state.liaisonLLMReply = d.content || ''; render(); })
        .catch(function (e) { remoteSetMsg(false, e.message); render(); });
    } }, ['发送']);
    var info = state.liaisonLLMModels ? ('模型：' + (state.liaisonLLMModels.model || '未配置')) : '';
    return h('div', { class: 'card' }, [
      h('div', { class: 'card-head' }, [h('h3', {}, ['LLM 网关'])]),
      h('div', { class: 'muted' }, [info]),
      field('消息', chat), send,
      state.liaisonLLMReply ? h('pre', { class: 'file-content' }, [state.liaisonLLMReply]) : null
    ]);
  }
  function liaisonPoliciesView() {
    var rows = state.liaisonPolicies.map(function (p) {
      return h('tr', {}, [h('td', {}, [p[0] || '']), h('td', {}, [p[1] || '']), h('td', {}, [p[2] || ''])]);
    });
    var sub = h('input', { placeholder: 'subject（角色，如 admin / user）' }, []);
    var obj = h('input', { placeholder: 'object（如 ssh:10.0.0.1 / files:* / *）' }, []);
    var act = h('input', { placeholder: 'action（如 connect / read / write / exec / *）' }, []);
    var add = h('button', { class: 'btn primary', onclick: function () {
      api('/api/liaison/policies', { method: 'POST', body: JSON.stringify({ sub: sub.value, obj: obj.value, act: act.value }) })
        .then(function () { remoteSetMsg(true, '策略已添加'); state.liaisonPolicies = []; state.remoteLoaded.policies = false; return loadLiaison().then(render); })
        .catch(function (e) { remoteSetMsg(false, e.message); render(); });
    } }, ['添加策略']);
    return h('div', { class: 'card' }, [
      h('div', { class: 'card-head' }, [h('h3', {}, ['Casbin 策略管理'])]),
      h('div', { class: 'muted' }, ['默认 superadmin/admin 拥有全部权限；可为普通用户显式授权。']),
      h('div', { class: 'table-wrap' }, [h('table', {}, [h('thead', {}, [h('tr', {}, [h('th', {}, ['subject']), h('th', {}, ['object']), h('th', {}, ['action'])])]), h('tbody', {}, rows)])]),
      field('subject', sub), field('object', obj), field('action', act), add
    ]);
  }
  function liaisonSSHView() {
    var host = h('input', { placeholder: '目标主机（overlay IP，如 10.77.0.2）' }, []);
    var port = h('input', { placeholder: '端口', type: 'number', value: 22 }, []);
    var user = h('input', { placeholder: '用户名', value: 'root' }, []);
    var pass = h('input', { placeholder: '密码', type: 'password' }, []);
    var termHost = h('div', { class: 'ssh-xterm', id: 'ssh-xterm' }, [h('div', { class: 'muted' }, ['（输入主机与凭据后点「连接」）'])]);
    var connectBtn = h('button', { class: 'btn primary', onclick: function () { liaisonSSHConnect(host, port, user, pass, termHost); } }, ['连接']);
    return h('div', { class: 'card' }, [
      h('div', { class: 'card-head' }, [h('h3', {}, ['Web SSH'])]),
      h('div', { class: 'form-row2' }, [host, port, user, pass, connectBtn]),
      termHost
    ]);
  }
  function liaisonSSHConnect(host, port, user, pass, termHost) {
    if (typeof Terminal === 'undefined' || typeof FitAddon === 'undefined') {
      termHost.replaceChildren(h('div', { class: 'err field' }, ['xterm.js 未加载']));
      return;
    }
    var term = new Terminal({ cursorBlink: true, fontSize: 13, theme: { background: '#171a1f' }, scrollback: 2000 });
    var fit = new FitAddon.FitAddon();
    term.loadAddon(fit);
    termHost.replaceChildren();
    term.open(termHost);
    fit.fit();
    term.focus();
    term.writeln('\x1b[33m正在连接 ' + host.value + ':' + port.value + '...\x1b[0m');
    var ws;
    try {
      var proto = location.protocol === 'https:' ? 'wss:' : 'ws:';
      ws = new WebSocket(proto + '//' + location.host + '/api/liaison/ws');
    } catch (e) { term.writeln('\x1b[31m[连接失败] ' + e.message + '\x1b[0m'); return; }
    ws.binaryType = 'arraybuffer';
    ws.onopen = function () {
      ws.send(JSON.stringify({ kind: 'ssh', host: host.value, port: Number(port.value || 22), user: user.value, password: pass.value, cols: term.cols, rows: term.rows }));
    };
    ws.onmessage = function (ev) {
      if (typeof ev.data === 'string') {
        try {
          var m = JSON.parse(ev.data);
          if (m.type === 'ready') { term.writeln('\x1b[32m[已连接]\x1b[0m'); term.focus(); }
          else if (m.type === 'error') { term.writeln('\x1b[31m[错误] ' + m.message + '\x1b[0m'); }
        } catch (e) { term.write(ev.data); }
      } else {
        term.write(new Uint8Array(ev.data));
      }
    };
    ws.onclose = function () { term.writeln('\x1b[33m[连接已关闭]\x1b[0m'); };
    ws.onerror = function () { term.writeln('\x1b[31m[连接错误]\x1b[0m'); };
    term.onData(function (data) {
      if (ws && ws.readyState === 1) ws.send(data);
    });
  }
  function liaisonVNCView() {
    var host = h('input', { placeholder: '目标主机（overlay IP，如 10.77.0.2）' }, []);
    var port = h('input', { placeholder: '端口', type: 'number', value: 5900 }, []);
    var pass = h('input', { placeholder: '密码（可选）', type: 'password' }, []);
    var wrap = h('div', { class: 'vnc-wrap', id: 'vnc-wrap' }, [h('div', { class: 'muted' }, ['（输入主机信息后点「连接」，需目标运行 VNC 服务）'])]);
    var connectBtn = h('button', { class: 'btn primary', onclick: function () { liaisonVNCConnect(host, port, pass, wrap); } }, ['连接']);
    return h('div', { class: 'card' }, [
      h('div', { class: 'card-head' }, [h('h3', {}, ['远程桌面（VNC）'])]),
      h('div', { class: 'form-row2' }, [host, port, pass, connectBtn]),
      wrap
    ]);
  }
  function liaisonVNCConnect(host, port, pass, wrap) {
    var ws;
    try {
      var proto = location.protocol === 'https:' ? 'wss:' : 'ws:';
      ws = new WebSocket(proto + '//' + location.host + '/api/liaison/ws');
    } catch (e) { wrap.replaceChildren(h('div', { class: 'err field' }, ['[连接失败] ' + e.message])); return; }
    ws.binaryType = 'arraybuffer';
    var canvas = null, ctx = null, imgData = null, W = 0, H = 0;
    function setMsg(t) { wrap.replaceChildren(h('div', { class: 'muted' }, [t])); }
    ws.onopen = function () {
      ws.send(JSON.stringify({ kind: 'desktop', sub: 'vnc', host: host.value, port: Number(port.value || 5900), password: pass.value }));
    };
    ws.onmessage = function (ev) {
      if (typeof ev.data === 'string') {
        try {
          var m = JSON.parse(ev.data);
          if (m.type === 'ready') {
            W = m.width; H = m.height;
            canvas = document.createElement('canvas');
            canvas.width = W; canvas.height = H;
            canvas.style.cssText = 'max-width:100%;background:#000;border-radius:6px;';
            ctx = canvas.getContext('2d');
            imgData = ctx.createImageData(W, H);
            wrap.replaceChildren(canvas);
            attachVNCInput(canvas, ws, W, H);
          } else if (m.type === 'error') { setMsg('[错误] ' + m.message); }
        } catch (e2) {}
      } else if (canvas) {
        var dv = new DataView(ev.data);
        var x = dv.getUint16(0), y = dv.getUint16(2), w = dv.getUint16(4), h = dv.getUint16(6);
        var px = new Uint8ClampedArray(ev.data, 8);
        for (var yy = 0; yy < h; yy++) {
          var srcOff = yy * w * 4;
          var dstOff = ((y + yy) * W + x) * 4;
          imgData.data.set(px.subarray(srcOff, srcOff + w * 4), dstOff);
        }
        ctx.putImageData(imgData, 0, 0);
      }
    };
    ws.onclose = function () { setMsg('[连接已关闭]'); };
    ws.onerror = function () { setMsg('[连接错误]'); };
  }
  function attachVNCInput(canvas, ws, W, H) {
    var buttonMask = 0;
    function sendPointer(ev, extra) {
      var scaleX = W / (canvas.clientWidth || 1), scaleY = H / (canvas.clientHeight || 1);
      var rect = canvas.getBoundingClientRect();
      var x = Math.round((ev.clientX - rect.left) * scaleX);
      var y = Math.round((ev.clientY - rect.top) * scaleY);
      if (x < 0) x = 0; if (y < 0) y = 0;
      if (x >= W) x = W - 1; if (y >= H) y = H - 1;
      var buf = new ArrayBuffer(7);
      var dv = new DataView(buf);
      dv.setUint8(0, 2);
      dv.setUint8(1, buttonMask | (extra || 0));
      dv.setUint16(2, x);
      dv.setUint16(4, y);
      ws.send(buf);
    }
    canvas.addEventListener('mousemove', function (e) { sendPointer(e, 0); });
    canvas.addEventListener('mousedown', function (e) { if (e.button === 0) buttonMask = 1; sendPointer(e, 0); });
    canvas.addEventListener('mouseup', function (e) { if (e.button === 0) buttonMask = 0; sendPointer(e, 0); });
    canvas.addEventListener('contextmenu', function (e) { e.preventDefault(); });
    canvas.tabIndex = 0;
    canvas.focus();
    canvas.addEventListener('keydown', function (e) { e.preventDefault(); vncKey(ws, e.keyCode, 1); });
    canvas.addEventListener('keyup', function (e) { vncKey(ws, e.keyCode, 0); });
  }
  function vncKey(ws, keyCode, down) {
    var buf = new ArrayBuffer(8);
    var dv = new DataView(buf);
    dv.setUint8(0, 1);
    dv.setUint8(1, down);
    dv.setUint32(4, keyCode);
    ws.send(buf);
  }
  function liaisonRDPView() {
    var host = h('input', { placeholder: '目标主机（overlay IP 或 Windows IP，如 10.77.0.2）' }, []);
    var port = h('input', { placeholder: '端口', type: 'number', value: 3389 }, []);
    var user = h('input', { placeholder: '用户名' }, []);
    var pass = h('input', { placeholder: '密码', type: 'password' }, []);
    var wrap = h('div', { class: 'vnc-wrap', id: 'rdp-wrap' }, [h('div', { class: 'muted' }, ['（输入 Windows 主机信息后点「连接」）'])]);
    var connectBtn = h('button', { class: 'btn primary', onclick: function () { liaisonRDPConnect(host, port, user, pass, wrap); } }, ['连接']);
    return h('div', { class: 'card' }, [
      h('div', { class: 'card-head' }, [h('h3', {}, ['远程桌面（RDP）'])]),
      h('div', { class: 'form-row2' }, [host, port, user, pass, connectBtn]),
      wrap
    ]);
  }
  function liaisonRDPConnect(host, port, user, pass, wrap) {
    var ws;
    try {
      var proto = location.protocol === 'https:' ? 'wss:' : 'ws:';
      ws = new WebSocket(proto + '//' + location.host + '/api/liaison/ws');
    } catch (e) { wrap.replaceChildren(h('div', { class: 'err field' }, ['[连接失败] ' + e.message])); return; }
    ws.binaryType = 'arraybuffer';
    var canvas = null, ctx = null, imgData = null, W = 0, H = 0;
    function setMsg(t) { wrap.replaceChildren(h('div', { class: 'muted' }, [t])); }
    ws.onopen = function () {
      ws.send(JSON.stringify({ kind: 'desktop', sub: 'rdp', host: host.value, port: Number(port.value || 3389), user: user.value, password: pass.value }));
    };
    ws.onmessage = function (ev) {
      if (typeof ev.data === 'string') {
        try {
          var m = JSON.parse(ev.data);
          if (m.type === 'ready') {
            W = m.width; H = m.height;
            canvas = document.createElement('canvas');
            canvas.width = W; canvas.height = H;
            canvas.style.cssText = 'max-width:100%;background:#000;border-radius:6px;';
            ctx = canvas.getContext('2d');
            imgData = ctx.createImageData(W, H);
            wrap.replaceChildren(canvas);
            attachVNCInput(canvas, ws, W, H);
          } else if (m.type === 'error') { setMsg('[错误] ' + m.message); }
        } catch (e2) {}
      } else if (canvas) {
        var dv = new DataView(ev.data);
        var x = dv.getUint16(0), y = dv.getUint16(2), w = dv.getUint16(4), h = dv.getUint16(6);
        var px = new Uint8ClampedArray(ev.data, 8);
        for (var yy = 0; yy < h; yy++) {
          var srcOff = yy * w * 4;
          var dstOff = ((y + yy) * W + x) * 4;
          imgData.data.set(px.subarray(srcOff, srcOff + w * 4), dstOff);
        }
        ctx.putImageData(imgData, 0, 0);
      }
    };
    ws.onclose = function () { setMsg('[连接已关闭]'); };
    ws.onerror = function () { setMsg('[连接错误]'); };
  }
'''

# 远程访问 + 远程管理菜单（插入到「隧道」菜单后）
REMOTE_NAV = r'''
        navDropdown('远程管理', [
          { label: '文件管理', active: state.view === 'liaison' && state.liaisonSection === 'files', onclick: function () { state.liaisonSection = 'files'; switchView('liaison'); } },
          { label: '数据库', active: state.view === 'liaison' && state.liaisonSection === 'db', onclick: function () { state.liaisonSection = 'db'; switchView('liaison'); } },
          { label: 'LLM 对话', active: state.view === 'liaison' && state.liaisonSection === 'llm', onclick: function () { state.liaisonSection = 'llm'; switchView('liaison'); } },
          { label: '策略管理', active: state.view === 'liaison' && state.liaisonSection === 'policies', onclick: function () { state.liaisonSection = 'policies'; switchView('liaison'); } },
          { label: 'Web SSH', active: state.view === 'liaison' && state.liaisonSection === 'ssh', onclick: function () { state.liaisonSection = 'ssh'; switchView('liaison'); } },
          { label: '远程桌面（VNC）', active: state.view === 'liaison' && state.liaisonSection === 'vnc', onclick: function () { state.liaisonSection = 'vnc'; switchView('liaison'); } },
          { label: '远程桌面（RDP）', active: state.view === 'liaison' && state.liaisonSection === 'rdp', onclick: function () { state.liaisonSection = 'rdp'; switchView('liaison'); } },
          { label: '远程桌面（CrossDesk）', active: state.view === 'crossdesk', onclick: function () { switchView('crossdesk'); } }
        ], state.view === 'liaison' || state.view === 'crossdesk'),
'''

REMOTE_CASE = r"""      case 'ddnsto': body = ddnstoView(); break;
      case 'liaison': body = liaisonView(); break;
      case 'crossdesk': body = crossdeskView(); break;
"""

REMOTE_SWITCHVIEW = r"""    else if (v === 'ddnsto') loadDDNSTO().then(render);
    else if (v === 'liaison') render();
    else if (v === 'crossdesk') loadCrossDesk().then(render);
"""


TUNNEL_NAV = r'''
        navDropdown('隧道', [
          { label: '客户端', active: state.view === 'tunnel' && state.tunnelSection === 'clients', onclick: function () { state.tunnelSection = 'clients'; switchView('tunnel'); } },
          { label: '参数下发', active: state.view === 'tunnel' && state.tunnelSection === 'clientSettings', onclick: function () { state.tunnelSection = 'clientSettings'; switchView('tunnel'); } },
          { label: '网络', active: state.view === 'tunnel' && state.tunnelSection === 'networks', onclick: function () { state.tunnelSection = 'networks'; switchView('tunnel'); } },
          { label: '服务端节点', active: state.view === 'tunnel' && state.tunnelSection === 'serverNodes', onclick: function () { state.tunnelSection = 'serverNodes'; switchView('tunnel'); } },
          { label: '路由', active: state.view === 'tunnel' && state.tunnelSection === 'routes', onclick: function () { state.tunnelSection = 'routes'; switchView('tunnel'); } },
          { label: '边缘服务', active: state.view === 'tunnel' && state.tunnelSection === 'edgeServices', onclick: function () { state.tunnelSection = 'edgeServices'; switchView('tunnel'); } },
          { label: '远程访问（DDNSTO）', active: state.view === 'ddnsto', onclick: function () { switchView('ddnsto'); } }
        ], state.view === 'tunnel' || state.view === 'ddnsto'),
'''

# switch 分发 case
TUNNEL_CASE = r"""      case 'tunnel': body = tunnelView(); break;
"""

# switchView 分支：否则 switchView('tunnel') 会落到 else loadHosts() 被改回 hosts
TUNNEL_SWITCHVIEW = r"""    else if (v === 'tunnel') render();
"""


# 密钥显示：列表接口默认脱敏，superadmin 显式点击后调用 reveal 接口取完整值。
SETTINGS_JS = r"""
  // ===== 密钥显示（superadmin 显式操作，服务端写审计）=====
  state.revealedSecrets = state.revealedSecrets || {};
  state.secretValues = state.secretValues || {};
  var _origSettingsView = settingsView;
  settingsView = function () {
    var node = _origSettingsView();
    if (!node || !node.querySelectorAll) return node;
    var wraps = node.querySelectorAll('[data-setting-key]');
    for (var i = 0; i < wraps.length; i++) {
      var wrap = wraps[i];
      var inp = wrap.querySelector('input[type="password"], input[data-secret-revealed]');
      if (!inp) continue;
      var key = wrap.getAttribute('data-setting-key');
      if (state.revealedSecrets[key] && state.secretValues[key] !== undefined) {
        inp.type = 'text';
        inp.setAttribute('data-secret-revealed', '1');
        inp.value = state.secretValues[key];
      }
      var btn = h('button', { type: 'button', class: 'btn ghost small' },
        [state.revealedSecrets[key] ? '隐藏' : '显示完整值']);
      btn.onclick = (function (key, inp, btn) {
        return function () {
          if (state.revealedSecrets[key]) {
            delete state.revealedSecrets[key];
            delete state.secretValues[key];
            inp.type = 'password';
            inp.removeAttribute('data-secret-revealed');
            var cur = (state.settings || []).filter(function (s) { return s.key === key; })[0];
            inp.value = cur ? (cur.value || '') : '';
            btn.textContent = '显示完整值';
            return;
          }
          api('/api/settings/reveal/' + encodeURIComponent(key)).then(function (d) {
            state.revealedSecrets[key] = true;
            state.secretValues[key] = (d && d.value) || '';
            inp.type = 'text';
            inp.setAttribute('data-secret-revealed', '1');
            inp.value = state.secretValues[key];
            btn.textContent = '隐藏';
          }).catch(function (e) { alert('读取完整密钥失败: ' + e.message); });
        };
      })(key, inp, btn);
      wrap.appendChild(h('div', { class: 'toolbar', style: 'margin-top:6px' }, [btn]));
    }
    // 恢复为配置文件值时清掉明文缓存，避免继续展示旧密钥。
    node.addEventListener('click', function (ev) {
      var t = ev.target;
      if (!t || !t.getAttribute) return;
      var k = t.getAttribute('data-key');
      if (k && String(t.className || '').indexOf('setting-reset') >= 0) {
        delete state.revealedSecrets[k];
        delete state.secretValues[k];
      }
    }, true);
    return node;
  };
"""

def inject(app_js):
    """在锚点注入隧道 + 远程访问 + 远程管理视图代码，返回注入后的内容。"""
    # 1. state 末尾注入 state 字段 + 视图函数
    anchor_state = "navOpen: null };"
    if anchor_state not in app_js:
        raise RuntimeError("未找到 state 末尾锚点: " + anchor_state)
    app_js = app_js.replace(anchor_state, anchor_state + "\n" + TUNNEL_JS + REMOTE_JS + CROSSDESK_JS + SETTINGS_JS, 1)

    # 2. 导航菜单注入（隧道下拉 + 远程访问 + 远程管理下拉）
    anchor_nav = "navDropdown('帮助', helpItems, false)"
    if anchor_nav not in app_js:
        raise RuntimeError("未找到导航锚点: " + anchor_nav)
    nav_block = TUNNEL_NAV.rstrip("\n") + "\n" + REMOTE_NAV.rstrip("\n") + "\n        " + anchor_nav
    app_js = app_js.replace(anchor_nav, nav_block, 1)

    # 3. switch case 注入
    anchor_case = "default: body = hostsView();"
    if anchor_case not in app_js:
        raise RuntimeError("未找到 switch 分发锚点: " + anchor_case)
    app_js = app_js.replace(anchor_case, TUNNEL_CASE.rstrip("\n") + "\n" + REMOTE_CASE.rstrip("\n") + "\n      " + anchor_case, 1)

    # 4. switchView 分支注入
    anchor_switchview = "else if (v === 'password') render();"
    if anchor_switchview not in app_js:
        raise RuntimeError("未找到 switchView 锚点: " + anchor_switchview)
    app_js = app_js.replace(anchor_switchview, anchor_switchview + "\n" + TUNNEL_SWITCHVIEW.rstrip("\n") + "\n" + REMOTE_SWITCHVIEW.rstrip("\n"), 1)

    # 5. KNOWN_VIEWS 加入 tunnel/ddnsto/liaison（hash 路由恢复）
    anchor_known = "ai: 1, assistant: 1"
    if anchor_known not in app_js:
        raise RuntimeError("未找到 KNOWN_VIEWS 锚点: " + anchor_known)
    app_js = app_js.replace(anchor_known, anchor_known + ",\n    tunnel: 1, ddnsto: 1, liaison: 1, crossdesk: 1", 1)

    return app_js


def main():
    os.makedirs(DST, exist_ok=True)

    # 1. 复制 index.html / assets / 图标
    for name in ["index.html", "favicon.ico", "apple-touch-icon.png"]:
        s = os.path.join(SRC, name)
        if os.path.exists(s):
            shutil.copy2(s, os.path.join(DST, name))
    # 注入 xterm.js 依赖（Web SSH 终端）
    index_path = os.path.join(DST, "index.html")
    with open(index_path, "r", encoding="utf-8") as f:
        idx = f.read()
    idx = idx.replace(
        '<link rel="stylesheet" href="/assets/app.css" />',
        '<link rel="stylesheet" href="/assets/app.css" />\n  <link rel="stylesheet" href="/assets/vendor/xterm.css" />',
    )
    idx = idx.replace(
        '<script src="/assets/app.js"></script>',
        '<script src="/assets/vendor/xterm.js"></script>\n  <script src="/assets/vendor/addon-fit.js"></script>\n  <script src="/assets/app.js"></script>',
    )
    with open(index_path, "w", encoding="utf-8") as f:
        f.write(idx)

    assets_dst = os.path.join(DST, "assets")
    os.makedirs(assets_dst, exist_ok=True)
    shutil.copy2(os.path.join(SRC, "assets", "app.css"), os.path.join(assets_dst, "app.css"))
    # 追加 iflygo 注入视图的补充样式（表单行/终端）
    with open(os.path.join(assets_dst, "app.css"), "a", encoding="utf-8") as f:
        f.write(EXTRA_CSS)
    # 复制 iflygo 自有 vendor 资源（xterm.js 等）
    vendor_dst = os.path.join(assets_dst, "vendor")
    os.makedirs(vendor_dst, exist_ok=True)
    vendor_src = os.path.join(ROOT, "web", "vendor")
    if os.path.isdir(vendor_src):
        for vf in os.listdir(vendor_src):
            shutil.copy2(os.path.join(vendor_src, vf), os.path.join(vendor_dst, vf))

    # 2. 注入隧道视图
    app_js_path = os.path.join(SRC, "assets", "app.js")
    with open(app_js_path, "r", encoding="utf-8") as f:
        app_js = f.read()
    app_js = inject(app_js)
    with open(os.path.join(assets_dst, "app.js"), "w", encoding="utf-8") as f:
        f.write(app_js)

    # 3. 复制 quickstart.json（upgrade_mgr 生成的页面 JSON）
    qs_src = os.path.join(ROOT, "third_party", "upgrade_mgr", "web", "quickstart.json")
    if os.path.exists(qs_src):
        shutil.copy2(qs_src, os.path.join(ROOT, "web", "quickstart.json"))

    print("✅ 前端合并完成：upgrade_mgr 前端 + 隧道管理视图 → web/dist")
    print("   请运行: node --check web/dist/assets/app.js 验证 JS 语法")


if __name__ == "__main__":
    main()
