# iFlyGo 🚀

iFlyGo 是面向云与边缘的**能力整合者（Capability Integrator）**：用**两个自包含的 Go 静态二进制**（`iflygo-server` / `iflygo-client`）把安全组网、主机运维、远程访问、远程桌面与智能调用统一到一个控制面。它不重复实现每个垂直能力，而是通过适配层、策略层和统一 API/MCP/CLI，安全地编排 Nebula、upgrade_mgr、grdp、CrossDesk、Coturn、Pion 等上游能力，并保留清晰的许可证与升级边界。

## ✨ 特性

### 能力整合
- ✅ **统一能力模型**：网络、主机、制品、任务、远程桌面、远程管理、远程访问统一为资源/策略/API
- ✅ **多入口一致**：Web、REST API、MCP、CLI 调用同一套能力，不要求用户理解底层引擎
- ✅ **智能路由与降级**：数据面 auto/tcp/udp、网关/副本健康切换、CrossDesk 原生信令/外部 Server 二选一
- ✅ **策略先行**：租户、RBAC、AI Token、审计、会话/任务状态覆盖所有能力调用
- ✅ **上游自动同步**：Nebula、upgrade_mgr、grdp、CrossDesk Web Client 由 CI 检测并开 PR

### 隧道（数据面去中心化）
- ✅ **P2P 优先**：UDP 打洞成功走直连，性能不受服务端带宽限制
- ✅ **智能数据面**：`auto`（UDP 优先，自动检测并切换 TCP 中继）/ `tcp`（强制 TCP）/ `udp`（仅 UDP）
- ✅ **零配置**：服务端自动开启 TCP 中继并通过心跳下发，客户端无需手工指定协议或地址
- ✅ **配置热加载**：服务端/客户端配置文件修改后自动生效；服务端设置可在页面配置
- ✅ **密钥可见可控**：设置页密钥默认脱敏；superadmin 可点「显示完整值」查看明文（服务端写审计）
- ✅ **端到端加密**：即使经 Relay/Edge 转发，也无法解密内容
- ✅ **高可用**：多 Lighthouse / Relay / Edge，一个挂掉自动切换
- ✅ **不安全路由 HA**：多网关加权 ECMP + 健康检查 + 自动故障切换
- ✅ **Web 管理**：Token 接入、IPAM、证书签发、配置下发、自定义域名/二级前缀
- ✅ **跨平台**：`CGO_ENABLED=0` 交叉编译，Linux / Windows / macOS / 树莓派 / NAS
- ✅ **多种部署**：二进制/systemd（含多副本 HA）、Windows 服务（SCM）、Docker Compose、Nginx 反向代理示例
- ✅ **移动客户端**：Android APK（armv7 / arm64 / x86 / x86_64 / universal，完整 VpnService 隧道，兼容 HarmonyOS 4/4.2 及以下）
- ✅ **远程桌面（CrossDesk）**：独立 CrossDesk Server + Coturn + Web 客户端集成，支持跨平台远控、桌面墙、文件传输、CLI/MCP、可信设备与自托管；原生信令可选 Redis 多副本

### 升级控制平台（完整复刻 upgrade_mgr）
- ✅ 主机清单 / 组件 / 制品 / 升级任务（灰度编排、批次、重试、取消、回滚；创建/预览仅包含在线主机）
- ✅ Agent 注册 / 心跳 / 指令下发 / 进度上报 / 自升级
- ✅ 多租户 + RBAC（用户/团队/角色/服务组/组织架构）+ 审计日志
- ✅ AI 接入（MCP/令牌/助手）+ 外部文件白名单 + 快速上手引导
- ✅ 主机自动合并（隧道 IP / 出口 IP+主机名）、在线删除保护与强制删除、手工新增主机
- ✅ Casdoor/FlyIAM 用户目录与用户管理（创建/更新/重置密码/管理员标记/本地授权）
- ✅ 用户字段定义自动同步（FlyIAM → 本地，配置/进度/日志）与 consul_mgr 按服务名称精确同步
- ✅ 三主题（🌞暖沙米 / 🌊冷蓝 / 🌙暗黑）+ Mac 圆角 + H5 自适应

### 远程访问（DDNSTO）
- ✅ 给客户端自动分配子域名 `<slug>.<ddnsto_domain>`，一键穿透到 overlay 目标
- ✅ 复用 edge 数据面（域名 → overlay 反向代理），无带宽套餐限制

### 远程管理套件（Liaison）
- ✅ Casbin RBAC 细粒度授权（策略存库，默认 superadmin/admin 全权限）
- ✅ Web SSH 终端（xterm.js + WebSocket 桥接 x/crypto/ssh）
- ✅ 文件管理 / Web 数据库查询 / LLM 网关（OpenAI 兼容）
- ✅ Web VNC 远程桌面（纯 Go RFB 客户端 + canvas 渲染，Raw/Hextile/CopyRect/Tight/ZRLE）
- ✅ Web RDP 远程桌面（fork grdp 移除 CGO + canvas 渲染）

### 双数据库
- ✅ **PostgreSQL + SQLite 双库**：同一套代码全功能支持，`$N`/`NOW()`/数组/时间戳/并发原语跨库适配

## 🏛️ 角色划分

| 二进制 | 角色 | 职责 |
|---|---|---|
| `iflygo-server` | `console` | Web/API、数据库、IPAM、PKI、Token、配置生成、域名 |
| | `lighthouse` | UDP 发现、NAT 打洞协调 |
| | `relay` | UDP 中继 |
| | `tcp-relay` | TCP 中继（UDP over TCP 兜底，配置 `tcp_relay.listen` 后由 console 进程启动） |
| | `edge` | 443 入口、Host/SNI 路由、ACME |
| | `gateway` | 不安全路由网关（转发/NAT/子网探测） |
| `iflygo-client` | — | Token 注册、overlay、L7 隧道、服务守护、自升级 |

## 🧠 能力整合者（Capability Integrator）

iFlyGo 的定位不是再造一个“大而全”的垂直系统，而是做**能力的编排层**：

- 每个上游只负责自己最擅长的引擎能力（组网、控制面、RDP、远控、TURN、媒体）；
- iFlyGo 负责统一身份、权限、租户、策略、网络、审计、生命周期和调用入口；
- 用户通过 Web / API / MCP / CLI 表达“要做什么”，由能力路由选择合适引擎；
- 上游可替换、可降级、可独立升级，避免单点锁定。

> 这里的“子模块”是广义能力引擎：既包括 `third_party/` 下的 Git 子模块，
> 也包括以 Docker 镜像、Go module 或官方 Release 接入的 CrossDesk Server、
> Coturn、Pion 等。

### 整合原则

- **统一能力模型**：把网络、主机、组件/制品、任务、远程桌面、远程管理、远程访问
  映射为统一的资源、动作、策略和审计事件。
- **统一入口**：同一能力在 Web、REST、MCP、CLI 中保持一致语义；底层是
  Nebula、CrossDesk、grdp 还是内置 Go 实现，对调用方透明。
- **策略先行**：租户边界、RBAC、AI Token、设备授权、审计在能力执行前生效；
  模型/自动化不能绕过权限直接调用底层。
- **适配器隔离**：上游以子模块、Go module、Docker 镜像或官方 Release 接入，
  许可证与升级边界清晰；iFlyGo 不修改上游协议。
- **智能选路与降级**：依据网络条件选择 UDP/TCP/relay/edge，依据健康状态切换
  gateway/副本，CrossDesk 信令可在原生 Go 与外部 Server 之间选择。
- **可观测**：每次能力调用产生审计、指标、会话/任务状态，能回答“谁在什么
  策略下调用了哪个引擎、结果如何”。

### 能力矩阵

| 能力域 | 能力引擎 | iFlyGo 的统一封装 | 智能调用方式 |
|---|---|---|---|
| 安全组网 | Nebula | 网络/IPAM/PKI/节点/路由/网关 | `auto` 数据面、健康检查、ECMP/故障切换 |
| 主机运维 | upgrade_mgr | 主机/组件/制品/升级任务/灰度/RBAC/审计 | 在线筛选、批次/重试/回滚、Agent 自升级 |
| Web 远控 | CrossDesk Web Client + 原生 Agent | `/crossdesk/web`、设备/会话/票据 | 原生信令/外部 Server 二选一、Redis 多副本 |
| RDP | grdp | Liaison Web RDP | 按目标主机与策略打开单会话 |
| SSH/VNC/DB/LLM | Liaison | 远程管理套件 | Casbin 策略 + WebSocket 单会话 |
| 远程访问 | edge + DDNSTO | 子域名/隧道/自定义域名 | 自动分配、Host/SNI 路由、边缘转发 |
| 实时媒体 | Pion | Agent 视频/音频/DataChannel | 编码/码率/帧率协商、PCM/ADPCM/VP8/H.264 |
| 智能调用 | MCP + AI Token + 工具注册 | 能力工具/技能/自然语言入口 | 模型选择工具 → 策略校验 → 执行 → 审计 |

### 目标调用链路

```text
Web / REST / CLI / MCP / AI
        ↓
统一能力清单 + 参数校验
        ↓
租户 / RBAC / AI Token / 设备授权 / 审批
        ↓
能力路由器（组网 / 运维 / 远控 / 媒体 / 访问）
        ↓
Nebula | upgrade_mgr | grdp | CrossDesk | Coturn | Pion
        ↓
审计 / 指标 / 会话与任务状态 / 失败回退
```

典型编排（目标交互）：

| 用户意图 | iFlyGo 编排的能力 |
|---|---|
| “把这批在线主机升级到 1.2.0” | `upgrade_mgr` 任务/批次/重试 + 在线主机筛选 + Agent 自升级 + 审计 |
| “打开设备 123 的桌面” | CrossDesk 设备授权/票据 + 原生信令或外部 Server + WebRTC/TURN 兜底 |
| “登录内网主机排查” | Nebula overlay + Liaison Web SSH/RDP + Casbin 策略 + 会话审计 |
| “给客户开一个临时访问入口” | DDNSTO 子域名 + edge Host/SNI 路由 + 证书 + 到期回收 |

> “智能”不等于绕过策略：模型或自动化只能调用已注册、已授权的能力；
> 高风险操作仍受 RBAC、租户边界、审计和人工确认约束。

### 当前基础与演进

- **已落地**：统一 Web/API/MCP/CLI、自动数据面、网关/副本故障切换、
  CrossDesk 原生信令与 Redis 多副本、上游子模块自动同步。
- **演进方向**：能力注册表/依赖图、跨模块工作流编排（如“发现主机 → 升级 →
  验证 → 回滚”）、基于时延/成本/合规策略的自动选路。

## 📦 当前状态

仓库骨架 + 控制面基础已就绪，业务持续开发中：

- [x] 两个二进制入口 + 版本注入
- [x] 多阶段 Dockerfile（builder=`iflyelf/ubuntu:latest`，runtime=`iflyelf/ubuntu:lite`）
- [x] GitHub Actions：CI / Docker 多架构发布 / 全平台二进制 / 上游版本更新
- [x] 控制面基础：store 双数据库（PostgreSQL + SQLite）、认证、IPAM、PKI、Token 注册、配置下发
- [x] Web 基础页面：登录 / 网络 / 客户端（响应式，原生 JS）
- [x] 客户端 Agent：enroll / run / config / status / service
- [x] overlay：嵌入 Nebula（证书、完整配置生成、启停、热加载、隧道状态）
- [x] 服务端节点：lighthouse / relay / edge / gateway 配置生成
- [x] 不安全路由 HA：多网关加权 + 健康探测 + 动态热加载（active-active / active-passive / fail-closed）
- [x] edge + 自定义域名：Host/SNI 路由反向代理（HTTP/TLS）、域名→overlay 目标
- [x] ACME 自动证书（Let's Encrypt，HTTP-01 + TLS-ALPN-01）
- [x] 证书续期 / 吊销（pki.blocklist）
- [x] Web 管理页面：客户端 / 网络 / 节点 / 路由 / 域名
- [x] 前端合并：upgrade_mgr 完整控制台（主机/组件/制品/任务/AI/RBAC/审计/设置）+ 隧道管理 + DDNSTO 远程访问 + Liaison 远程管理
- [x] 双数据库（PostgreSQL + SQLite）全量支持（58 handler + 192 路由 + 44 迁移）
- [x] DDNSTO 远程访问：子域名自动分配 + edge 穿透
- [x] Liaison 远程管理套件：Casbin RBAC / Web SSH / 文件管理 / Web DB / LLM 网关
- [x] 数据面模式 auto/tcp/udp + TCP Relay（UDP 被封锁时经 TCP 承载 overlay 流量）
- [x] 服务端/客户端配置文件热加载；服务端中继配置与网络 Nebula 设置可在页面配置
- [x] 主机自动合并 / 在线删除保护与强制删除 / 手工新增主机
- [x] Casdoor 用户目录/用户管理、用户字段自动同步、consul_mgr 按服务名称同步
- [x] Android APK 客户端：gomobile + VpnService 完整隧道（兼容 HarmonyOS 4）
- [x] 部署文档与模板：systemd / Windows SCM / Docker Compose / Nginx

## 🔌 控制面 API（已实现）

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/health` `/ready` | 健康检查 |
| POST | `/api/auth/login` `/logout` | 登录/登出 |
| GET | `/api/auth/userinfo` | 当前用户 |
| GET/POST | `/api/networks` | 网络列表/创建（自动生成 Nebula CA + 可选 nebula 设置） |
| DELETE | `/api/networks/{id}` | 删除网络 |
| GET/POST | `/api/server-nodes` | 服务端节点（lighthouse/relay/edge/gateway） |
| GET | `/api/server-nodes/{id}/bundle` | 服务端节点配置包（含 Nebula 配置） |
| DELETE | `/api/server-nodes/{id}` | 删除服务端节点 |
| GET/POST | `/api/clients` | 客户端列表/创建（分配 IP + 签发 Nebula 证书 + enroll token） |
| GET/DELETE | `/api/clients/{id}` | 客户端详情/删除 |
| POST | `/api/clients/{id}/enroll-token` | 重新生成安装 token |
| GET | `/api/clients/{id}/bundle` | 下载配置包 |
| POST | `/api/agent/register` | Agent 用 token 注册 |
| POST | `/api/agent/heartbeat` | Agent 心跳 |
| GET | `/api/agent/config` | Agent 拉取配置 |
| GET/POST | `/api/networks/{id}/routes` | 不安全路由列表/创建（加权网关） |
| DELETE | `/api/routes/{id}` | 删除路由 |
| GET/POST | `/api/edge-services` | 边缘服务（自定义域名 → overlay 目标） |
| DELETE | `/api/edge-services/{id}` | 删除边缘服务 |
| GET | `/api/server-nodes/{id}/edge-routes` | 边缘节点路由表 |

### 远程访问（DDNSTO）

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/api/ddnsto/access` | 远程访问条目列表 |
| POST | `/api/ddnsto/access` | 开通远程访问（自动分配子域名 + 创建 edge 映射） |
| DELETE | `/api/ddnsto/access/{id}` | 删除远程访问 |

### 远程管理套件（Liaison）

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/api/liaison/ws` | WebSocket 通道（SSH/RDP/VNC 终端） |
| GET/PUT/DELETE | `/api/liaison/files*` | 文件管理（列目录/读/写/上传/删除） |
| GET/POST/DELETE | `/api/liaison/db/connections*` | Web 数据库连接管理 |
| POST | `/api/liaison/db/query` | 执行 SQL 查询 |
| GET/POST | `/api/liaison/llm/*` | LLM 网关（模型/对话） |
| GET/POST/DELETE | `/api/liaison/policies` | Casbin 策略管理（superadmin） |

### 主机 / 用户目录（upgrade_mgr 同步新增）

| 方法 | 路径 | 说明 |
|---|---|---|
| POST | `/api/hosts` | 手工新增主机（租户隔离，IP 冲突 409） |
| GET | `/api/hosts/deletable-ids` | 按当前筛选返回可删除主机 ID（`force=1` 可包含在线主机） |
| GET | `/api/consul-mgr/services` | 列出 consul_mgr 服务组内服务名称（按服务同步） |
| GET | `/api/users/directory` | Casdoor 用户目录（分页/搜索，合并本地租户/角色） |
| POST | `/api/casdoor/users` | 创建 Casdoor 用户并开通本地授权 |
| PUT | `/api/casdoor/users/{username}` | 更新 Casdoor 用户资料 |
| POST | `/api/casdoor/users/{username}/reset-password` | 重置密码 |
| POST | `/api/casdoor/users/{username}/admin` | 设置/取消 Casdoor 管理员 |
| GET/PUT | `/api/flyiam/sync-user-fields/config` | 用户字段自动同步配置 |
| GET | `/api/flyiam/sync-user-fields/progress` | 当前同步进度 |
| GET/DELETE | `/api/flyiam/sync-user-fields/logs` | 同步历史/清理日志 |

## 🔧 本地构建

```bash
make build       # 构建当前平台 server/client 到 bin/
make cross       # 交叉编译全部平台到 dist/
make test        # 单元测试
make test-race   # 并发竞态检查（含 Nebula 测试补丁）
make vet         # 静态检查
```

构建命令等价于：

```bash
CGO_ENABLED=0 go build -trimpath -ldflags "-s -w" -o bin/iflygo-server ./cmd/server
CGO_ENABLED=0 go build -trimpath -ldflags "-s -w" -o bin/iflygo-client ./cmd/client
```

## 🚀 部署

> 发布产物：GitHub Releases 的 `latest` 提供 7 个平台的
> `iflygo-server-*` / `iflygo-client-*`（Linux/macOS 为 `.tar.gz`，Windows 为 `.zip`，
> zip 内已包含 `wintun.dll`），同时提供自动升级用原始二进制、
> `iflygo-client-manifest.json`、`checksums.txt` 与可选的
> `install-windows-monitor.exe`。
> 容器镜像：`iflyelf/iflygo:latest`、`swr.cn-east-3.myhuaweicloud.com/iflyelf/iflygo:latest`
>（`linux/amd64`、`linux/arm64`）。

### 部署拓扑

| 组件 | 典型位置 | 说明 |
|---|---|---|
| `iflygo-server`（console） | 控制面主机 + PostgreSQL | Web/API、IPAM、PKI、配置生成、DDNSTO/Liaison |
| `iflygo-server`（lighthouse/relay/edge/gateway） | 独立节点/容器 | Nebula 数据面；每个节点从控制台下载自己的配置包 |
| `iflygo-client` | Linux / Windows / macOS | enroll 后运行；需要 TUN 与 `NET_ADMIN` |
| PostgreSQL / SQLite | console 依赖 | 生产推荐 PostgreSQL；SQLite 适合单机/体验 |

### 前置条件

- Linux：内核支持 TUN/TAP，存在 `/dev/net/tun`；客户端与数据面节点需要 root 或 `CAP_NET_ADMIN`。
- Windows 客户端：Windows 10/11 或 Server 2016+，管理员权限；使用 zip 包（内含 `wintun.dll`）。
- 端口（默认值/常用值，均可配置；以实际配置为准）：

| 端口 | 协议 | 用途 |
|---|---|---|
| 8090 | TCP | 控制面 Web/API（`server.port`） |
| 8091 | TCP | TCP 中继（默认控制面端口 +1；`tcp_relay.listen`） |
| 443 | TCP/UDP | Edge HTTPS / Nebula（数据面节点） |
| 6688 | UDP | Lighthouse / Relay（节点 `public_port`，示例值） |
| 80 | TCP | 可选：ACME HTTP-01 |
| 5432 / 6379 | TCP | 外部 PostgreSQL / Redis（不对外暴露） |

- 生产建议 HTTPS。`server.external_url` 必须填**浏览器/客户端实际访问地址**，不是监听地址。

---

### 方式一：二进制部署（Linux systemd，推荐）

> **云服务器要求**：控制面与数据面节点运行在云服务器上。控制面通过公网
> LB/EIP 暴露；`lighthouse` / `relay` / `edge` 必须拥有公网 IP/EIP（或 1:1 NAT）。
> 控制台里的 `overlay_ip4/6` 是**隧道 IP**，`public_host:public_port` 是同一台
> 云服务器的**公网入口**，两者一一对应；不要把内网 IP 或容器 Service 名填进
> `public_host`（除非客户端也只在同一 VPC）。详见 10.5。

#### 0. 发布产物与校验

| 文件 | 用途 |
|---|---|
| `iflygo-server-<os>-<arch>.tar.gz` | 控制面 / 数据面服务端 |
| `iflygo-client-<os>-<arch>.tar.gz` | Linux / macOS 客户端 |
| `iflygo-client-windows-<arch>.zip` | Windows 客户端（含 `wintun.dll`） |
| `iflygo-client-<os>-<arch>` / `.exe` | 自动升级使用的原始二进制 |
| `iflygo-client-manifest.json` | 客户端升级清单（版本、SHA256、下载 URL） |
| `install-windows-monitor.exe` | 可选：主机监控一体化安装器 |
| `iflygo-android-armv7.apk` | Android 隧道客户端：armeabi-v7a（32 位 ARM） |
| `iflygo-android-arm64.apk` | Android 隧道客户端：arm64-v8a（64 位 ARM） |
| `iflygo-android-x86.apk` | Android 隧道客户端：x86（32 位模拟器） |
| `iflygo-android-x86_64.apk` | Android 隧道客户端：x86_64（64 位模拟器） |
| `iflygo-android-universal.apk` | Android 隧道客户端：全架构通用包 |
| `iflygo-android.apk` | 兼容旧下载名（等同 universal） |
| `iflygo-android-sha256.txt` | Android APK 校验和 |
| `checksums.txt` | 二进制/客户端制品的 SHA256（Android 见上一行） |

```bash
PROXY="https://proxy.xiaonuo.live/proxy?url="
BASE="https://github.com/iflyelf/iflygo/releases/latest/download"
# 国内默认走代理；海外可改为 DOWNLOAD="$BASE"
DOWNLOAD="${PROXY}${BASE}"

wget -q -c -O /tmp/checksums.txt "${DOWNLOAD}/checksums.txt"
cd /tmp
sha256sum -c checksums.txt --ignore-missing
```

> 新增能力：客户端 `self-update` / `--auto-update` 会读取
> `iflygo-client-manifest.json`，校验 SHA256 后替换二进制；
> 服务端通过 `/api/client/update` 与 `/api/client/download` 提供清单与下载跳转。

#### 1. 下载并安装

```bash
# 按需替换 ARCH：amd64 / arm64 / arm
ARCH=amd64
PROXY="https://proxy.xiaonuo.live/proxy?url="
BASE="https://github.com/iflyelf/iflygo/releases/latest/download"
# 国内默认走代理；海外可改为 DOWNLOAD="$BASE"
DOWNLOAD="${PROXY}${BASE}"
cd /tmp

wget -q -c -O "iflygo-server-linux-${ARCH}.tar.gz" "${DOWNLOAD}/iflygo-server-linux-${ARCH}.tar.gz"
wget -q -c -O "iflygo-client-linux-${ARCH}.tar.gz" "${DOWNLOAD}/iflygo-client-linux-${ARCH}.tar.gz"
wget -q -c -O checksums.txt "${DOWNLOAD}/checksums.txt"

# 使用 release 中的原始文件名校验（缺失的其他平台会跳过）
sha256sum -c checksums.txt --ignore-missing

tar -xzf "iflygo-server-linux-${ARCH}.tar.gz" -C /tmp
tar -xzf "iflygo-client-linux-${ARCH}.tar.gz" -C /tmp

install -m 0755 "/tmp/iflygo-server-linux-${ARCH}" /usr/local/bin/iflygo-server
install -m 0755 "/tmp/iflygo-client-linux-${ARCH}" /usr/local/bin/iflygo-client

/usr/local/bin/iflygo-server -version
/usr/local/bin/iflygo-client version
```

> 国内默认使用代理前缀 `https://proxy.xiaonuo.live/proxy?url=`；该域名使用可信证书，
> 无需跳过 TLS 校验。海外可改为直连 `DOWNLOAD="$BASE"`。
> Release 页面同时提供「国内代理下载」与「GitHub 直连」两列链接。

#### 2. 准备数据库

生产推荐 PostgreSQL 12+：

```bash
sudo -u postgres psql <<'SQL'
CREATE USER iflygo WITH PASSWORD 'change-me';
CREATE DATABASE iflygo OWNER iflygo;
SQL
```

单机/体验也可用 SQLite：

```bash
export DATABASE_DRIVER=sqlite
export SQLITE_PATH=/var/lib/iflygo/iflygo.db
```

> 首次启动会自动执行迁移，无需手工导入 SQL。SQLite 仅建议单实例。

#### 3. 目录与配置

```bash
install -d -m 0755 /etc/iflygo /var/lib/iflygo/artifacts
```

`/etc/iflygo/config.yaml`：

```yaml
server:
  host: 0.0.0.0
  port: 8090
  external_url: https://iflygo.example.com
  web_embedded: true
  cookie_secure: auto
  trust_proxy: true
  # Nginx 在其它机器时追加代理 IP/CIDR
  trusted_proxies: ["127.0.0.1", "::1"]

database:
  driver: postgres
  dsn: postgresql://iflygo:change-me@127.0.0.1:5432/iflygo?sslmode=disable
  max_open_conns: 50
  max_idle_conns: 10

auth:
  provider: builtin
  admin_username: admin
  admin_password: ""          # 建议用 ADMIN_PASSWORD 环境变量覆盖

artifact:
  dir: /var/lib/iflygo/artifacts
  storage_type: local
  max_concurrent_uploads: 4
  lock_wait: 30m

tcp_relay:
  mode: auto                  # auto / tcp / udp（客户端默认数据面模式）
  listen: ""                  # 留空 = 8091（控制面端口 +1）
  advertise: ""               # 反向代理/端口映射时填对外地址，如 iflygo.example.com:8091
  token: ""                   # 可选共享令牌，客户端自动获取

client:
  dns: "10.77.0.1"            # 客户端默认 DNS（网络级 DNS 优先）
  mtu: 1280                   # 客户端默认 MTU（网络级 MTU 优先）
  interval: 30s               # 客户端心跳间隔
  dns_route: false            # 公网 DNS 自动下发 /32 主机路由（需网关 NAT）
  auto_nat: true              # 网关匹配 Agent 后自动应用 NAT，健康切换自动重建
  auto_nat_max_retries: 5     # NAT 失败最大自动重试次数（达到后停止并告警）
  auto_nat_webhook: ""        # NAT 失败/恢复告警 Webhook（可选）
  egress_exclude: ""          # 全量出口额外排除网段（逗号分隔 CIDR）

log:
  level: info
```

敏感项建议放入环境变量文件 `/etc/iflygo/server.env`：

```bash
ADMIN_PASSWORD=change-me
SESSION_SECRET=$(openssl rand -hex 32)
DATABASE_URL=postgresql://iflygo:change-me@127.0.0.1:5432/iflygo?sslmode=disable
SERVER_EXTERNAL_URL=https://iflygo.example.com
# TCP_RELAY_ADVERTISE=iflygo.example.com:8091
# TCP_RELAY_TOKEN=change-me
# CLIENT_DNS=10.77.0.1
# CLIENT_MTU=1280
# CLIENT_INTERVAL=30s
# CLIENT_DNS_ROUTE=false
# CLIENT_AUTO_NAT=true
# CLIENT_AUTO_NAT_MAX_RETRIES=5
# CLIENT_AUTO_NAT_WEBHOOK=https://hooks.example.com/iflygo
# CLIENT_EGRESS_EXCLUDE=10.0.0.0/8,192.168.0.0/16
# 客户端自动升级（页面「设置 → 客户端升级」也可配置，页面优先）
CLIENT_UPDATE_ENABLED=true
# 国内无法直连 GitHub 时，清单与制品也走代理：
CLIENT_UPDATE_MANIFEST_URL=https://proxy.xiaonuo.live/proxy?url=https://github.com/iflyelf/iflygo/releases/latest/download/iflygo-client-manifest.json
CLIENT_UPDATE_BASE_URL=https://proxy.xiaonuo.live/proxy?url=https://github.com/iflyelf/iflygo/releases/latest/download
# 海外直连示例：
# CLIENT_UPDATE_MANIFEST_URL=https://github.com/iflyelf/iflygo/releases/latest/download/iflygo-client-manifest.json
# CLIENT_UPDATE_BASE_URL=https://github.com/iflyelf/iflygo/releases/latest/download
```

> 优先级：**页面设置 > 环境变量 > 配置文件 > 内置默认值**。
> 管理员密码为空时首次启动会生成随机密码并打印一次日志。

#### 4. systemd 启动

```bash
# 从仓库复制 deploy/systemd/iflygo-server.service（仅下载二进制时也可按文件内容手写）
install -m 0644 deploy/systemd/iflygo-server.service /etc/systemd/system/
systemctl daemon-reload
systemctl enable --now iflygo-server
journalctl -u iflygo-server -f
```

首次登录：`http://<server>:8090`，用户名 `admin`，密码为 `ADMIN_PASSWORD`
（未设置时见首次启动日志）。

> 仅部署 console 时，可从 service 文件删除 `AmbientCapabilities` / `CapabilityBoundingSet`。
> 数据面角色（lighthouse/relay/edge/gateway）需要 `CAP_NET_ADMIN`，edge 绑定 443 需要 `CAP_NET_BIND_SERVICE`。
>
> systemd 模板已与 upgrade_mgr 对齐：标准输出/错误统一写入 journald
> （`StandardOutput=journal` / `StandardError=journal`），并设置
> `TasksMax=infinity`、`LimitCORE=infinity`、`LimitNOFILE=infinity`、
> `LimitNPROC=infinity`。若发行版或安全基线要求更严格，可用
> `systemctl edit iflygo-server` 通过 drop-in 下调，无需修改主 unit。

#### 5. 接入 Linux 客户端

推荐直接使用页面脚本（自动完成下载、enroll、systemd 与自动升级）：

1. 页面 → **隧道 → 客户端 → 创建客户端**；
2. 点击 **安装命令**，在弹窗中选择 Linux，复制脚本到目标主机执行；
3. 或复制 enroll token，按下方手动步骤安装。

手动安装：

```bash
sudo iflygo-client enroll \
  --server https://iflygo.example.com \
  --token '<ENROLL_TOKEN>' \
  --state-dir /var/lib/iflygo-client

# 前台运行（需要 root / TUN）
sudo iflygo-client run --state-dir /var/lib/iflygo-client

# 安装为 systemd 服务（默认写入 --auto-update）
sudo iflygo-client service install \
  --state-dir /var/lib/iflygo-client \
  --config /etc/iflygo/client.yaml \
  --auto-update

# 检查自动升级是否可用
sudo iflygo-client self-update --server https://iflygo.example.com --check
```

> `enroll` 会自动把服务端下发的全部文件写入状态目录：
> `ca.crt`、`node.crt`、`node.key`、`config.yml`、`routes.json`、`client.yaml`。
> 注册完成后直接 `run` 即可，无需手工维护配置。

客户端配置文件 `/etc/iflygo/client.yaml`（支持约 2 秒热加载；默认由服务端 Bundle 自动写入）：

```yaml
interval: 30s
data_plane:
  mode: auto                 # auto / tcp / udp
  tcp_relay: ""              # 留空自动从服务端发现
  tcp_relay_token: ""        # 留空自动获取
```

查看状态 / 重新拉取配置：

```bash
iflygo-client status --state-dir /var/lib/iflygo-client
iflygo-client config --state-dir /var/lib/iflygo-client
```

> 客户端只需要出站 TCP 8090/8091（以及出站 UDP，用于 P2P/打洞）；不需要固定的入站 UDP 端口。
> TCP 中继模式说明见下方「数据面与 TCP Relay」。
>
> 服务端页面配置的 DNS/MTU/心跳间隔/数据面模式/TCP 中继会随 enroll/config
> 自动写入 `client.yaml`，客户端无需手工填写。

#### 6. 接入 Windows / macOS 客户端

1. 下载 `iflygo-client-windows-amd64.zip`（或 `arm64`）并解压；
2. **保持目录结构**：`iflygo-client-windows-amd64.exe` 与
   `dist\windows\wintun\bin\amd64\wintun.dll` 在同一父目录下；
3. 以管理员身份打开 PowerShell：

```powershell
$proxy = "https://proxy.xiaonuo.live/proxy?url="
$base = "https://github.com/iflyelf/iflygo/releases/latest/download"
$download = "$proxy$base"
$zip = Join-Path $env:TEMP "iflygo-client-windows-amd64.zip"
Invoke-WebRequest -UseBasicParsing "$download/iflygo-client-windows-amd64.zip" -OutFile $zip
Expand-Archive -Path $zip -DestinationPath "$env:TEMP\iflygo-client-windows-amd64" -Force
Set-Location "$env:TEMP\iflygo-client-windows-amd64"

.\iflygo-client-windows-amd64.exe enroll `
  --server https://iflygo.example.com `
  --token "<ENROLL_TOKEN>" `
  --state-dir C:\ProgramData\iflygo

.\iflygo-client-windows-amd64.exe run --state-dir C:\ProgramData\iflygo

# 安装为 Windows 服务（SCM，开机自启）
.\iflygo-client-windows-amd64.exe service install `
  --state-dir C:\ProgramData\iflygo `
  --config C:\ProgramData\iflygo\client.yaml `
  --auto-update
```

> Windows 服务以 LocalSystem 运行，需要管理员权限以加载 wintun 驱动。
> 若使用裸 `.exe`（不下载 zip），需手动补齐 `dist\windows\wintun\bin\<arch>\wintun.dll`。
> `service install` 默认写入 `--auto-update`，并配置 SCM 恢复动作。

**macOS（二进制）**：

```bash
# 按需替换 ARCH：amd64 / arm64
ARCH=arm64
PROXY="https://proxy.xiaonuo.live/proxy?url="
BASE="https://github.com/iflyelf/iflygo/releases/latest/download"
# 国内默认走代理；海外可改为 DOWNLOAD="$BASE"
DOWNLOAD="${PROXY}${BASE}"
cd /tmp
curl -fL -o "iflygo-client-darwin-${ARCH}.tar.gz" "${DOWNLOAD}/iflygo-client-darwin-${ARCH}.tar.gz"
tar -xzf "iflygo-client-darwin-${ARCH}.tar.gz"
sudo install -m 0755 "iflygo-client-darwin-${ARCH}" /usr/local/bin/iflygo-client

sudo iflygo-client enroll \
  --server https://iflygo.example.com \
  --token '<ENROLL_TOKEN>' \
  --state-dir /var/lib/iflygo-client
```

macOS 可使用页面生成的 LaunchDaemon 脚本（推荐），或手写
`/Library/LaunchDaemons/com.iflyelf.iflygo-client.plist`：

```xml
<key>ProgramArguments</key><array>
  <string>/usr/local/bin/iflygo-client</string><string>run</string>
  <string>--state-dir</string><string>/var/lib/iflygo-client</string>
  <string>--auto-update</string>
</array>
<key>RunAtLoad</key><true/>
<key>KeepAlive</key><true/>
```

```bash
sudo launchctl bootstrap system /Library/LaunchDaemons/com.iflyelf.iflygo-client.plist
```

#### 7. 自动升级与接入脚本

**一键接入脚本**：

- 页面 **隧道 → 客户端 → 安装命令** 会弹出 Linux / macOS / Windows 脚本；
- 脚本自动完成：下载当前平台二进制 → `enroll` → 安装服务 → 开启自动升级；
- Linux/Windows 脚本内置独立主机监控（`node_exporter` / `windows_exporter`，
  独立服务、独立目录、端口 16666），监控安装失败不影响客户端；
  监控与客户端/CrossDesk 的启动、升级、卸载互不影响；
  设置 `WITH_MONITOR=0`（Linux）或 `IFLYGO_WITH_MONITOR=0`（Windows）可跳过；
- 页面 **远程桌面（CrossDesk）→ 生成接入脚本** 可生成主机端脚本，
  支持 Linux systemd、macOS launchd、Windows 计划任务，并可附带
  `--file-root`、`--audio`、`--video-codec vp8`。

**自动升级**：

- Release 附带 `iflygo-client-manifest.json`（版本、各平台文件、SHA256）；
- 在 **设置 → 客户端升级** 配置清单 URL 与制品基础 URL；
- 手动检查/升级：

```bash
iflygo-client self-update --server https://iflygo.example.com --check
iflygo-client self-update --server https://iflygo.example.com
```

- 服务模式默认开启自动升级（`service install` 写入 `--auto-update`），
  也可前台运行：

```bash
sudo iflygo-client run --state-dir /var/lib/iflygo-client --auto-update
```

- 检查间隔默认 6 小时；Unix 升级后原地 `exec`，Windows 退出 75 由 SCM
  恢复动作拉起；旧版本备份在状态目录 `backup/`。
- 公开接口：`GET /api/client/update?os=&arch=&version=`、
  `GET /api/client/download?os=&arch=&format=raw|package`。

**主机监控接入脚本（升级控制平台）**：

- 主机页 **生成接入脚本（自动化）** 使用永久自动化令牌，Linux 安装
  `upgrade-agent` + Node Exporter，Windows 使用一体化安装器；
- 永久令牌接口：`GET /api/agent/install-monitor/token`（纯文本，供脚本读取）、
  `GET ...?format=json`（页面展示）、`POST`（管理员轮换）；
- 需在 `server.agent_binary_dir` 放置 `upgrade-agent` 平台二进制；
  Windows 安装器由 Release 构建并上传；
- 该脚本/令牌接口与 upgrade_mgr 一致，仅建议内网使用，务必用防火墙限制来源；
- 一体化安装脚本使用默认租户（tenant 1）；多租户环境请使用「自动化令牌」按租户创建。

#### 8. CrossDesk 主机端（二进制）

推荐使用页面脚本：

- **远程桌面（CrossDesk）→ 生成接入脚本**；
- 选择 Linux / macOS / Windows，可填写 `--file-root`，勾选音频/视频；
- 脚本自动下载二进制、创建设备凭据、安装 systemd/launchd/计划任务，并启用自动升级。

手动部署 Linux 主机端：

```bash
PROXY="https://proxy.xiaonuo.live/proxy?url="
BASE="https://github.com/iflyelf/iflygo/releases/latest/download"
# 国内默认走代理；海外可改为 DOWNLOAD="$BASE"
DOWNLOAD="${PROXY}${BASE}"
ARCH=amd64
cd /tmp
curl -fL -o "iflygo-client-linux-${ARCH}" "${DOWNLOAD}/iflygo-client-linux-${ARCH}"
sudo install -m 0755 "iflygo-client-linux-${ARCH}" /usr/local/bin/iflygo-client
sudo mkdir -p /var/lib/iflygo-crossdesk
```

`/etc/systemd/system/iflygo-crossdesk.service`：

```ini
[Unit]
Description=iFlyGo CrossDesk Host Agent
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
ExecStart=/usr/local/bin/iflygo-client crossdesk host \
  --server=https://iflygo.example.com \
  --credentials=/var/lib/iflygo-crossdesk/device.json \
  --auto-update
Restart=always
RestartSec=3

# 标准输出/错误日志：统一交给 journald
StandardOutput=journal
StandardError=journal
SyslogIdentifier=iflygo-crossdesk

# ***** 资源限制（与 upgrade_mgr 的 systemd 模板对齐）*****
TasksMax=infinity
LimitCORE=infinity
LimitNOFILE=infinity
LimitNPROC=infinity

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now iflygo-crossdesk
journalctl -u iflygo-crossdesk -f
```

常用参数：

| 参数 | 说明 |
|---|---|
| `--file-root <dir>` | 开放文件浏览/传输目录，可重复；不填则关闭文件传输 |
| `--file-max-upload <MB>` | 单文件上传上限 |
| `--audio` | 主机系统音频 → 浏览器（Linux 默认 `parec`；其他平台可用 `--audio-cmd`） |
| `--mic` | 浏览器麦克风 → 主机播放（`--mic-play-cmd` 可覆盖） |
| `--video-codec vp8\|h264` | 标准 WebRTC 视频轨道（需 ffmpeg） |
| `--video-hwaccel auto` | H.264 硬件编码预设 |
| `--capture-cmd "grim -t png -"` | 外部抓屏（Wayland 等） |

> 首次启动自动注册设备，凭据保存到 `--credentials` 指定路径（0600）。
> Linux 采集需要 X11 会话；Windows/macOS 需授予屏幕录制/辅助功能权限。
> 视频/音频采集依赖 ffmpeg；未启用的能力不会创建对应通道。

#### 9. 升级 / 卸载

**服务端升级**：

```bash
# 1. 备份数据库与 /var/lib/iflygo（CA、制品）
# 2. 下载并校验新版本
PROXY="https://proxy.xiaonuo.live/proxy?url="
BASE="https://github.com/iflyelf/iflygo/releases/latest/download"
DOWNLOAD="${PROXY}${BASE}"   # 海外可改为 DOWNLOAD="$BASE"
cd /tmp
wget -q -c -O iflygo-server-linux-amd64.tar.gz "${DOWNLOAD}/iflygo-server-linux-amd64.tar.gz"
wget -q -c -O checksums.txt "${DOWNLOAD}/checksums.txt"
sha256sum -c checksums.txt --ignore-missing
tar -xzf iflygo-server-linux-amd64.tar.gz

# 3. 替换并重启（迁移自动执行）
install -m 0755 /tmp/iflygo-server-linux-amd64 /usr/local/bin/iflygo-server
systemctl restart iflygo-server
```

**客户端升级**：

```bash
# 手动检查 / 升级（推荐先 --check）
iflygo-client self-update --server https://iflygo.example.com --check
iflygo-client self-update --server https://iflygo.example.com

# 服务自动升级（service install 默认开启）
# 检查间隔默认 6h；Unix 原地 exec，Windows 退出 75 由 SCM/计划任务拉起
systemctl status iflygo-client
```

> 自动升级依赖 Release 的 `iflygo-client-manifest.json` 与 `VERSION`。
> 发布新版本时必须提升 `VERSION`，否则清单版本相同不会触发升级。
> 旧版已安装服务建议重新执行 `service install`，以获得 `--auto-update`
> 与 Windows SCM 恢复动作。

**CrossDesk 主机端升级**：同一 `iflygo-client` 二进制；使用 `--auto-update` 时自动升级，
或重新执行接入脚本覆盖安装。

```bash
systemctl restart iflygo-crossdesk
```

**卸载**：

```bash
# 服务端
systemctl disable --now iflygo-server
rm -f /etc/systemd/system/iflygo-server.service
rm -rf /opt/iflygo /var/lib/iflygo   # 确认已备份 CA/数据库/制品后再删

# 隧道客户端
iflygo-client service uninstall || true
rm -f /usr/local/bin/iflygo-client
rm -rf /var/lib/iflygo-client

# CrossDesk 主机端
systemctl disable --now iflygo-crossdesk
rm -f /etc/systemd/system/iflygo-crossdesk.service
rm -rf /var/lib/iflygo-crossdesk

# 监控与客户端/CrossDesk 独立，需单独卸载
curl -fsSL "$BASE/api/external/binary/node-exporter-install.sh" | bash -s -- uninstall -y
```

Windows 卸载：

```powershell
.\iflygo-client.exe service uninstall
Remove-Item -Recurse -Force "$env:ProgramData\iFlyGo"
```

macOS 卸载：

```bash
sudo launchctl bootout system /Library/LaunchDaemons/com.iflyelf.iflygo-client.plist
sudo rm -f /Library/LaunchDaemons/com.iflyelf.iflygo-client.plist
sudo rm -rf /usr/local/bin/iflygo-client /var/lib/iflygo-client
```

---

#### 10. 多服务端 / 高可用部署（二进制）

适用于控制面多副本 + 多数据面节点的生产拓扑。

**二进制下载（单机 / 高可用通用）**

单机版和高可用版使用同一个 `iflygo-server` 发布包；高可用时每台云服务器
分别下载同版本、同架构的包。国内默认走代理：

```bash
PROXY="https://proxy.xiaonuo.live/proxy?url="
BASE="https://github.com/iflyelf/iflygo/releases/latest/download"
# 国内默认走代理；海外可改为 DOWNLOAD="$BASE"
DOWNLOAD="${PROXY}${BASE}"

# 按云服务器架构选择：amd64 / arm64 / arm
ARCH=amd64
cd /tmp
wget -q -c -O "iflygo-server-linux-${ARCH}.tar.gz" \
  "${DOWNLOAD}/iflygo-server-linux-${ARCH}.tar.gz"
wget -q -c -O /tmp/checksums.txt "${DOWNLOAD}/checksums.txt"
sha256sum -c /tmp/checksums.txt --ignore-missing
tar -xzf "iflygo-server-linux-${ARCH}.tar.gz"
```

> 单机版：一台云服务器运行 `console`（可加 `lighthouse,relay`），使用本地
> PostgreSQL 或 SQLite。高可用版：每台 console / 数据面节点都执行上面的下载，
> 统一版本后按 `10.2`～`10.5` 配置共享数据库、Redis、制品存储与公网隧道映射。

##### 10.1 拓扑

```text
              公网 DNS / L4/L7 LB :443（EIP）
              ┌────────────┼────────────┐
        console-1       console-2       console-3
        （云服务器）    （云服务器）    （云服务器）
              └────────────┼────────────┘
                 PostgreSQL（共享）
                 Redis（共享；CrossDesk 跨副本信令必需）
                 S3/OSS 或 NFS（共享制品）

  数据面（云服务器，每台一个公网 IP/EIP）：
  lighthouse × N   relay × N   edge × N   gateway × N
  overlay IP  ←→  public_host:public_port（控制台维护映射）
```

##### 10.2 控制面多实例要求

- **必须 PostgreSQL**；SQLite 仅支持单实例（不要多个进程共享同一个 SQLite 文件）。
- 所有 console：
  - 会话密钥必须使用同一策略：要么所有副本显式设置相同的 `SESSION_SECRET`
    （至少 16 字节，如 `openssl rand -hex 32`），要么全部留空，由首个实例
    生成并写入共享数据库、其余副本自动复用。**不要一部分设置、一部分留空**，
    否则各副本签发的会话互不认可。
  - 相同 `server.external_url`（LB 对外地址，不是某个节点地址）。该值会写入
    安装命令、CrossDesk 信令地址和 WebSocket 地址。
  - 客户端 / Agent 只配置 LB 域名（enroll、心跳、配置拉取、升级），不要写死
    某个 console 的 IP，否则该副本故障后无法自动切换。
  - `trust_proxy: true`，`trusted_proxies` 填 LB / 反向代理的 IP 或 CIDR
    （默认只信任本机回环；代理在其它机器时不填会退回 TCP 对端地址）。
  - 相同 `ADMIN_USERNAME` 与首次启动密码；`EnsureAdmin` 只在 `local_users`
    为空时创建账号，后续以数据库为准，不会覆盖已有密码。
  - 相同二进制版本，滚动升级，不要长期混跑新旧版本。
  - `server.agent_binary_dir`（默认 `./dist`）内容一致：随版本一起发布或挂载
    共享目录，否则 `/api/agent/binary/*`、安装脚本和 Agent 自升级可能取到
    不同版本。
- 共享制品存储（任选其一）：
  - `artifact.storage_type: s3`；
  - `artifact.storage_type: oss`；
  - 或 NFS 挂载到所有 console 的同一路径（不要各节点本地盘）。
- 制品上传会按制品键加 PostgreSQL advisory lock，防止并发写同一文件；
  但下载仍直接读存储，所以存储本身必须共享。
- 共享 Redis（推荐；CrossDesk 跨副本信令必需）：
  - 多副本共享 HTTP 缓存，避免某个实例写操作后其他实例缓存不失效；
  - CrossDesk 的在线状态、Host/Guest 关系、`session_ticket` 和跨副本消息
    都依赖 Redis；
  - Redis 不可用时自动降级，不会阻塞启动，但 CrossDesk 会退回单副本模式。
- 数据库迁移：启动时自动执行。升级相关表使用 PostgreSQL advisory lock
  串行化；隧道表迁移建议**先启动一个实例完成迁移，再扩容/启动其余实例**。
  滚动升级时一次只更新一个 console，确认 `/ready` 后再继续。
- 后台任务：
  - 站点维护、任务编排（灰度/升级调度）用 PostgreSQL advisory lock 抢占执行权，
    同一时刻只有一个实例推进；
  - 任务批量删除、Agent 指令下发队列用 `FOR UPDATE SKIP LOCKED` 认领，
    多副本可并行且不会重复处理同一行；
  - 外部文件可用性探测等只写 Prometheus 指标的轻量任务每实例各自运行，
    不参与选主。
- 页面设置多副本同步：除标记“需重启”的项外，其余可写设置每 5 秒从数据库
  同步一次，保存后其他副本无需重启。Redis / Consul / 制品 / TCP 中继变更会
  自动热重载；监听端口、`session_secret`、`cookie_secure` 等需重启项仍按
  页面提示重启后由启动加载统一生效。
- 健康检查：`GET /ready`（只校验数据库连通性，不校验 Redis / 制品存储）。
- PostgreSQL 连接数要按副本数核算：每个 console 默认 `max_open_conns: 50`，
  且连接池会自动抬到至少「`artifact.max_concurrent_uploads` + 4」。
  多副本时请相应提高数据库 `max_connections`，或下调单实例连接数。
- 限流/防爆破是**单实例内存计数**：多副本时整体阈值会随副本数放大，重启后清零。
  需要严格全局限流时，在 LB / WAF 层按真实客户端 IP 再做一层。
- `/metrics` 是单实例指标：Prometheus 需要逐个副本抓取，不能只抓 LB；
  全局统计需在 Prometheus 侧聚合。

示例 `artifact`（S3）：

```yaml
artifact:
  storage_type: s3
  s3_endpoint: https://s3.example.com
  s3_region: us-east-1
  s3_bucket: iflygo-artifacts
  s3_access_key: change-me
  s3_secret_key: change-me
  s3_use_ssl: true
  max_concurrent_uploads: 4
  lock_wait: 30m
```

##### 10.3 Nginx 多 upstream 示例

完整可复制配置见 `deploy/nginx/iflygo-ha.conf`（HTTP）与
`deploy/nginx/iflygo-ha-stream.conf`（TCP 中继），下面为关键片段。

```nginx
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}

upstream iflygo_console {
    # WebSocket / 长轮询尽量固定到同一后端；L4 LB 也可用源地址哈希。
    # 注意：ip_hash 不能与 backup 参数同时使用（Nginx 限制），
    # 需要备用节点时请用 L4 LB + keepalived VIP，或改 round-robin。
    ip_hash;
    server 10.0.0.11:8090 max_fails=3 fail_timeout=10s;
    server 10.0.0.12:8090 max_fails=3 fail_timeout=10s;
    server 10.0.0.13:8090 max_fails=3 fail_timeout=10s;
}

server {
    listen 443 ssl http2;
    server_name iflygo.example.com;

    client_max_body_size 2g;
    proxy_read_timeout 3600s;
    proxy_send_timeout 3600s;

    location / {
        proxy_pass http://iflygo_console;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection $connection_upgrade;
        proxy_next_upstream error timeout http_502 http_503 http_504;
    }

    # Web SSH / VNC / RDP：关闭缓冲，避免画面/终端卡顿
    location /api/liaison/ws {
        proxy_pass http://iflygo_console;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection $connection_upgrade;
        proxy_buffering off;
        proxy_read_timeout 86400s;
        proxy_send_timeout 86400s;
    }
}
```

启用共享 Redis 后，`/crossdesk/signal` 可以走普通多副本 upstream，无需固定。
**未启用 Redis 时**必须固定到单个 console，可在同一个 `server` 块中增加
（示例固定到 console-1，原因见 10.4）：

```nginx
# 若修改了 crossdesk.signal_path，这里的路径也要同步
location = /crossdesk/signal {
    proxy_pass http://10.0.0.11:8090;
    proxy_http_version 1.1;
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection $connection_upgrade;
    proxy_buffering off;
    proxy_read_timeout 86400s;
    proxy_send_timeout 86400s;
}
```

> 启用共享 Redis 后，可删除上面的 `location = /crossdesk/signal`，让信令
> 直接走 `iflygo_console`；未启用 Redis 时才需要固定单副本。

TCP 中继（默认 `tcp_relay.mode: auto` 时，每个 console 监听 `server.port + 1`，
默认 8091；中继按连接转发，无跨连接状态，LB 可以按连接分发）：

```nginx
stream {
    upstream iflygo_relay {
        server 10.0.0.11:8091 max_fails=3 fail_timeout=10s;
        server 10.0.0.12:8091 max_fails=3 fail_timeout=10s;
    }
    server {
        listen 8091;
        proxy_pass iflygo_relay;
        proxy_timeout 3600s;
    }
}
```

所有 console 使用相同且非空的令牌（否则中继会接受任意来源）：

```bash
TCP_RELAY_TOKEN=change-me
TCP_RELAY_ADVERTISE=iflygo.example.com:8091
```

> `TCP_RELAY_ADVERTISE` 必须指向 LB 的对外地址（不是某个 console 的内网地址），
> 否则客户端会绕过 LB 直连单副本。页面保存的 `tcp_relay.*` 会通过数据库同步，
> 环境变量只作为初始值。
>
> 同一台主机跑多个 console 时，`server.port` 与 `tcp_relay.listen` 必须错开，
> 否则 8091 会冲突；生产建议副本分散到不同主机/故障域。
>
> 前置还有代理时，`ip_hash` 看到的可能是代理 IP；应改用 L4 源地址哈希，
> 或在 Nginx 上用 `real_ip` 模块还原真实客户端 IP。
> `/api/agent/*` 为长轮询，LB 空闲超时必须大于 `agent.poll_hold`（默认 20s）；
> Agent 状态与指令队列在数据库，不要求会话粘滞。
> `/api/liaison/ws`、`/crossdesk/signal` 等 WebSocket 还需支持 Upgrade 和长连接。

##### 10.4 CrossDesk / 远程桌面在 HA 下的行为

CrossDesk 原生信令有两种运行模式：

**A. 启用共享 Redis（推荐，Host / Guest 可跨副本）**

所有 console 连接同一个 Redis（相同 `mode` / `host` / `db` / `prefix` / 密码）：

```yaml
redis:
  enabled: true
  mode: single          # single / cluster / sentinel 均可
  host: 10.0.0.20
  port: 6379
  db: 0
  prefix: "iflygo:"
  password: change-me
```

- 设备、密码、密钥、加入票据、授权、审计在 PostgreSQL；
- 在线状态（带 90s TTL）、Host/Guest 关系、`session_ticket` 在 Redis；
- 信令消息通过 Redis Pub/Sub 投递到用户所在副本，**Host 与 Guest 可以在
  不同 console**；
- 管理页会话列表与 `/crossdesk/stats` 的 `transmissions` 是全局视图；
  `connections` 仍是当前实例的本地连接数；`devices` 来自数据库；
- Redis Pub/Sub 是 **at-most-once**：目标副本宕机/断连瞬间的消息可能丢失，
  客户端需要重连或重发；presence TTL 为 90s，实例宕机后最多 90s 内仍可能
  显示在线；
- `/crossdesk/signal` 可以走普通多副本 upstream，L4/L7 均可，但 LB 必须
  支持 WebSocket Upgrade 和长连接超时。

**B. 未启用 Redis（单副本 / 实验）**

- Hub 退化为进程内状态，Host 与 Guest 必须落在同一个 console；
- LB 必须把 `/crossdesk/signal` 固定到一个 console（L7 路径固定，或整个
  入口只指向单副本）；
- WebSocket 重连到其它副本会中断进行中的会话。

> Redis 的 `prefix` 必须所有副本一致，且不要与其它环境共用无前缀的键。
> Redis 只监听内网/容器网络并设置密码；它保存在线状态与信令路由，
> 泄露后可被伪造跨副本投递。
> Redis Cluster 的 Pub/Sub 会按 channel 所在 slot 路由，每个副本只订阅
> 自己的一个 channel，可直接使用；若使用代理/中间件，请确认其支持 Pub/Sub。

TURN 只是媒体中继，可独立部署多副本 / Coturn 集群（共享同一 `turn_secret`），
不依赖信令所在实例。

> Liaison 的 VNC/RDP/Web 终端是**单条 WebSocket 内的会话**，由处理该连接的
> console 独立完成；连接断开即结束，不要求跨副本共享状态，但 LB 必须支持
> Upgrade 且空闲超时足够长。

##### 10.5 数据面多节点（云服务器 + 公网 IP ↔ 隧道 IP）

数据面节点应部署在**带公网 IP/EIP 的云服务器**上（或 1:1 NAT 映射到公网）。
控制台创建节点时，把同一台云服务器的两个地址对应起来：

| 云服务器 | 角色 | 隧道 IP（overlay） | 公网 IP/EIP（`public_host`） | 端口（`public_port`） |
|---|---|---|---|---|
| node-a | lighthouse | `10.77.0.1` | `203.0.113.10` | `6688/UDP` |
| node-b | relay | `10.77.0.2` | `203.0.113.11` | `6688/UDP` |
| node-c | edge | `10.77.0.3` | `203.0.113.12` | `443/TCP` |

- `overlay_ip4/6` 留空自动分配；它是**隧道内地址**，不是云服务器网卡 IP。
- `public_host` 必须是云服务器**公网 IP/EIP 或域名**；`public_port` 是安全组/
  防火墙放通的端口。
- 控制台把 `隧道 IP → public_host:public_port` 写入 lighthouse 的
  `static_host_map`，客户端/其它节点靠这个映射找到该节点。
- 云服务器只有内网 IP + NAT 时，填 NAT 后的公网 EIP，并把公网端口映射到节点
  实际监听端口。
- 不要把控制面内网地址、K8s Service 名或容器名填进 `public_host`；公网客户端
  无法解析。仅当所有客户端都在同一 VPC 时才可使用内网地址。
- 每台节点按角色放通安全组；同一台机器跑多个角色时端口不要冲突。
- 控制台会拒绝 `lighthouse` / `relay` / `edge` 缺少 `public_host` 或
  `public_port` 的创建/编辑请求，避免生成不可达的 `static_host_map`。

每个数据面节点独立安装二进制，不需要数据库：

1. 控制台 **隧道 → 服务端节点** 创建节点，按上表填写角色、隧道 IP 与
   公网 IP/EIP、公网端口；
2. 下载该节点配置包，保存为：

```text
/etc/iflygo/node/ca.crt
/etc/iflygo/node/node.crt
/etc/iflygo/node/node.key
/etc/iflygo/node/config.yml
```

3. 安装 systemd 模板并修改角色：

```bash
install -m 0644 deploy/systemd/iflygo-node.service /etc/systemd/system/
# 编辑 ExecStart：
#   -role lighthouse
#   -role relay
#   -role lighthouse,relay
#   -role edge -edge-addr :443 -edge-routes /etc/iflygo/edge-routes.json
systemctl daemon-reload
systemctl enable --now iflygo-node
```

4. 多节点：
   - lighthouse / relay 可部署多个，客户端自动切换；
   - edge 可多节点 + DNS 轮询/LB；路由表更新后替换 JSON 并重启 edge；
   - gateway 支持多节点加权 ECMP、健康检查、active-active/active-passive/fail-closed；
   - 同一进程可用 `-role lighthouse,relay` 合并角色，共用同一份 overlay 配置。

端口与权限：

| 节点 | 端口 | 权限 |
|---|---|---|
| console | 8090/TCP（内部，`server.port`） | 无特殊 |
| lighthouse / relay | 节点 `public_port`/UDP（文档示例 6688） | `CAP_NET_ADMIN` |
| edge | 443/TCP（+80 ACME） | `CAP_NET_ADMIN` + `CAP_NET_BIND_SERVICE` |
| gateway | overlay / NAT | `CAP_NET_ADMIN` |
| TCP relay | 8091/TCP（默认 `server.port + 1`） | 无特殊 |

> 创建服务端节点时**必须显式填写 `public_port`**，并与节点实际监听端口、防火墙/
> 安全组、NAT 映射保持一致；留空生成的配置无法被其它节点按固定地址访问。
> 客户端默认监听随机端口（`listen.port: 0`），不需要为客户端开放入站。
>
> 生产建议 console 与 edge 分机部署，避免 443 冲突；数据面节点使用 host 网络或
> 正确的 UDP 端口映射。纯数据面不需要 `-c` 配置文件，也不需要 PostgreSQL。

##### 10.6 多区域

- 每个区域独立 console + 数据库 + Redis + 数据面，客户端 enroll 到最近区域；
- 不建议跨高延迟区域共享同一个 PostgreSQL；
- 跨区域访问通过 edge / DDNSTO / 公网入口，不把 overlay 拉成跨洲大二层。

##### 10.7 滚动升级与回滚

1. 备份 PostgreSQL 与共享制品存储；
2. 替换一个 console 的二进制并重启，确认 `GET /ready` 正常、日志无迁移错误；
3. 再依次替换其余 console；不要同时重启全部副本；
4. 升级数据面节点（按角色分批），最后让客户端通过自动升级更新；
5. 数据库迁移通常不可逆：回滚二进制前先确认旧版本能兼容新 schema，
   否则用升级前的数据库快照恢复。

> 客户端自动升级依赖版本号：发布前必须提升 `VERSION`，清单版本相同则跳过。
> 旧版已安装服务建议重新执行 `iflygo-client service install`，以获得
> `--auto-update` 和 Windows SCM 恢复动作。

##### 10.8 验证

```bash
# LB 健康检查
curl -fsS https://iflygo.example.com/ready

# 每个 console 直连检查
curl -fsS http://10.0.0.11:8090/ready
curl -fsS http://10.0.0.12:8090/ready

# 每个 console 的 TCP 中继监听
ss -lntp | grep ':8091'

# CrossDesk 统计（需开启 CrossDesk；connections 是当前实例，
# devices/transmissions 在启用共享 Redis 后为全局视图）
curl -fsS https://iflygo.example.com/crossdesk/stats
# 分别直连两个 console 对比 transmissions，应看到相同的全局会话
curl -fsS http://10.0.0.11:8090/crossdesk/stats
curl -fsS http://10.0.0.12:8090/crossdesk/stats

# 数据面
systemctl status iflygo-node

# 客户端
iflygo-client status --state-dir /var/lib/iflygo-client
```

---

### 方式二：Docker / Docker Compose（快速体验/控制面）

#### 镜像

- Docker Hub：`iflyelf/iflygo:latest`
- 华为云 SWR：`swr.cn-east-3.myhuaweicloud.com/iflyelf/iflygo:latest`

镜像内同时包含 `iflygo-server` 与 `iflygo-client`，默认入口是 `iflygo-server`。

#### Compose 一键启动（Console + PostgreSQL）

```bash
cd deploy/docker
cp .env.example .env
cp config.example.yaml config.yaml
# 编辑 .env：至少设置 POSTGRES_PASSWORD / ADMIN_PASSWORD / SESSION_SECRET
# 编辑 config.yaml：external_url、tcp_relay.advertise 等
docker compose up -d
docker compose logs -f server
```

默认映射：

- `8090/tcp` 控制面 Web/API
- `8091/tcp` TCP 中继

访问 `http://<host>:8090`，用 `admin` + `ADMIN_PASSWORD` 登录。

> 数据卷：`pgdata`（PostgreSQL）、`iflygo-data`（`/data/artifacts`）。
> 配置文件以只读方式挂载；修改后 `docker compose restart server`（`tcp_relay` 支持热加载）。

#### 最小 docker run（SQLite，单机体验）

```bash
docker run -d --name iflygo \
  -p 8090:8090 -p 8091:8091 \
  -e TZ=Asia/Shanghai \
  -e SERVER_EXTERNAL_URL=http://127.0.0.1:8090 \
  -e ADMIN_USERNAME=admin \
  -e ADMIN_PASSWORD=change-me \
  -e SESSION_SECRET="$(openssl rand -hex 32)" \
  -e DATABASE_DRIVER=sqlite \
  -e SQLITE_PATH=/data/iflygo.db \
  -e ARTIFACT_DIR=/data/artifacts \
  -v iflygo-data:/data \
  iflyelf/iflygo:latest
```

#### 数据面角色容器

lighthouse/relay/edge 需要 Nebula 配置包、UDP 与 TUN，推荐 **host 网络**：

```bash
docker run -d --name iflygo-lighthouse \
  --network host \
  --cap-add NET_ADMIN \
  --device /dev/net/tun \
  --workdir /etc/iflygo/node \
  -v /etc/iflygo/node:/etc/iflygo/node:ro \
  -e TZ=Asia/Shanghai \
  iflyelf/iflygo:latest \
  -role lighthouse \
  -overlay-config /etc/iflygo/node/config.yml
```

edge 示例：

```bash
docker run -d --name iflygo-edge \
  --network host \
  --cap-add NET_ADMIN \
  --device /dev/net/tun \
  --workdir /etc/iflygo/node \
  -v /etc/iflygo/node:/etc/iflygo/node:ro \
  -v /etc/iflygo/edge-routes.json:/etc/iflygo/edge-routes.json:ro \
  iflyelf/iflygo:latest \
  -role edge \
  -overlay-config /etc/iflygo/node/config.yml \
  -edge-addr :443 \
  -edge-routes /etc/iflygo/edge-routes.json
```

> 控制面与 edge 不要同时占用宿主机 443；生产建议 console 与 edge 分机部署，或使用独立 IP/端口。

#### 客户端容器（可选）

客户端需要 TUN 与 host 网络（P2P 打洞/源地址更稳定）：

```bash
# enroll（一次性）
docker run --rm --network host \
  -v iflygo-client:/var/lib/iflygo-client \
  --entrypoint /usr/local/bin/iflygo-client \
  iflyelf/iflygo:latest enroll \
    --server https://iflygo.example.com \
    --token '<ENROLL_TOKEN>' \
    --state-dir /var/lib/iflygo-client

# 长期运行
docker run -d --name iflygo-client \
  --network host \
  --cap-add NET_ADMIN \
  --device /dev/net/tun \
  -v iflygo-client:/var/lib/iflygo-client \
  --entrypoint /usr/local/bin/iflygo-client \
  iflyelf/iflygo:latest run --state-dir /var/lib/iflygo-client
```

> 客户端容器需要覆盖 `--entrypoint`（镜像默认入口是 server）；容器内不建议用
> `service install`，直接 `run` 即可。

---

### 方式三：数据面节点（lighthouse / relay / edge / gateway）

> 节点应部署在带公网 IP/EIP 的云服务器上。`public_host` 填云服务器公网
> IP/EIP 或域名，`public_port` 填安全组放通的端口；`overlay_ip4/6` 是隧道 IP。
> 两者一一对应，控制台会据此生成 `static_host_map`。

> 数据面节点使用 `-role <角色> -overlay-config ...` 启动时进入**纯数据面模式**：
> 不连接数据库、不启动 8090 控制面，只运行 Nebula/Edge。需要同时提供控制面时，
> 把 `console` 加入 `-role`（如 `-role console,lighthouse`）。

1. 控制台创建网络；
2. **服务端节点**中创建节点，填写 `roles`（如 `lighthouse`、`relay`、`edge`）与
   `public_host` / `public_port`（必须与节点实际监听/映射一致）；
3. 在页面下载该节点的配置包（或调用
   `GET /api/server-nodes/{id}/bundle`），保存为：

```text
/etc/iflygo/node/ca.crt
/etc/iflygo/node/node.crt
/etc/iflygo/node/node.key
/etc/iflygo/node/config.yml
```

4. 按角色启动：

```bash
# lighthouse（UDP 发现 / 打洞协调）
iflygo-server -role lighthouse -overlay-config /etc/iflygo/node/config.yml

# relay（UDP 中继）
iflygo-server -role relay -overlay-config /etc/iflygo/node/config.yml

# edge（HTTPS/域名入口；路由表从页面下载或 GET /api/server-nodes/{id}/edge-routes）
iflygo-server -role edge \
  -overlay-config /etc/iflygo/node/config.yml \
  -edge-addr :443 \
  -edge-routes /etc/iflygo/edge-routes.json

# gateway（不安全路由/NAT/子网探测）
iflygo-server -role gateway -overlay-config /etc/iflygo/node/config.yml
```

> 使用仓库中的 `deploy/systemd/iflygo-node.service`（已设置
> `WorkingDirectory=/etc/iflygo/node`，config.yml 内的相对 pki 路径可直接使用），
> 按角色修改 `ExecStart` 后安装即可。也可把 `pki.ca/cert/key` 改为绝对路径：
> ```yaml
> pki:
>   ca: /etc/iflygo/node/ca.crt
>   cert: /etc/iflygo/node/node.crt
>   key: /etc/iflygo/node/node.key
> ```
>
> 一个进程可用逗号组合角色（如 `-role lighthouse,relay`），共用同一份 overlay 配置；
> 控制台（console）与数据面建议分开部署，避免重启/升级互相影响；
> 纯数据面节点无需 PostgreSQL，也不需要 `-c` 配置文件。
>
> edge 的 TLS 可用 `-edge-tls-cert/-edge-tls-key` 或 ACME：
> `-edge-acme-email ops@example.com -edge-acme-cache /var/lib/iflygo/acme`。

---

### 远程桌面（CrossDesk 集成）

iFlyGo 通过独立服务集成 [CrossDesk](https://github.com/kunkundi/crossdesk)：

- **CrossDesk Server + Coturn**：WSS 信令、设备身份/密码、在线状态、TURN 中继；
- **Web 客户端**：浏览器远控；
- **官方桌面/移动/CLI/MCP 客户端**：桌面墙、文件传输、音频、多显示器、可信设备等；
- **纯 Go 静态主机端 Agent**：`iflygo-client crossdesk host`，`CGO_ENABLED=0`
  交叉编译，内置屏幕采集与键鼠注入，无需安装 CrossDesk 桌面客户端；
- **iFlyGo 页面**：服务状态探活、Web 客户端嵌入、下载入口、自托管配置提示。

部署（独立 Docker Compose，host 网络）：

```bash
cd deploy/docker/crossdesk
cp .env.example .env
# 编辑 EXTERNAL_IP / INTERNAL_IP / COTURN_AUTH_SECRET / COTURN_STATELESS_NONCE_SECRET
docker compose up -d
```

然后进入 **设置 → 远程桌面（CrossDesk）** 填写服务地址并启用；
打开 **远程管理 → 远程桌面（CrossDesk）** 查看状态与 Web 客户端。

> CrossDesk 客户端为 GPL-3.0、Server 为 LGPL-3.0，以独立镜像/进程运行，
> 不链接进 iFlyGo 的 MIT 代码。详细部署、端口、证书与客户端配置见
> `deploy/docker/crossdesk/README.md`。
>
> **Phase 1 原生 Go 信令已实现**：开启「使用 iFlyGo 原生 Go 信令」后，
> CrossDesk 客户端可连接 `wss://<iflygo-host>/crossdesk/signal`。设备 ID/密码、
> Ed25519 设备密钥、重连令牌、改密、Join/SDP/ICE 转发、TURN 临时凭据、
> 设备/会话管理均由 iFlyGo 提供。
>
> **Phase 2 内置 Web 客户端**：Web 客户端源码来自
> `third_party/crossdesk-web-client`（LGPL-3.0，子模块），由
> `scripts/sync_crossdesk_web.py` 三方合并到 `web/crossdesk` 并保留
> PCM/麦克风/原生帧补丁。原生信令模式下由 iFlyGo 直接提供
> （`/crossdesk/web/`），并自动注入原生 WSS/STUN 配置，无需单独部署静态站点。
> 管理员在设备列表点「连接」会生成 60 秒一次性 join_ticket，Web 客户端免输设备密码；
> 「授权」可把该免密连接权限授予普通 iFlyGo 用户，票据记录签发人/来源 IP/使用 IP。
> 「桌面墙」支持最多 9 台设备 iframe 网格（独立会话；跨会话群控仍待媒体层）。
> MCP 已提供 CrossDesk 状态、设备/会话列表、免密票据、桌面墙与断开工具。
>
> CLI 管理（无需另装工具）：
> ```bash
> iflygo-client crossdesk status  --server https://iflygo.example.com --username admin --password '***'
> iflygo-client crossdesk devices --server https://iflygo.example.com --username admin --password '***'
> iflygo-client crossdesk connect --device 123456789 --server ... --username ... --password ...
> iflygo-client crossdesk deskhub --devices 123456789,987654321 --server ... --username ... --password ...
> ```
>
> **Phase 3 纯 Go 静态 Agent**：`iflygo-client crossdesk host` 可直接作为主机端，
> 使用 X11（Linux）、GDI（Windows）、CoreGraphics（macOS）采集屏幕，通过 Pion
> DataChannel 发送分片 JPEG，注入键鼠事件，并支持双向文本剪贴板、
> 画质/帧率协商、多显示器切换、受限目录文件传输、ADPCM 音频，
> 以及可选的 WebRTC VP8/H.264 视频轨道（ffmpeg 编码）。
> 二进制保持 `CGO_ENABLED=0`，可交叉编译：
> ```bash
> # 首次运行自动注册设备并保存凭据；也可显式指定 --device/--password
> iflygo-client crossdesk host --server https://iflygo.example.com
> # 指定设备与画质
> iflygo-client crossdesk host --server https://iflygo.example.com \
>   --device 123456789 --password '******' --fps 15 --quality 70 --max-width 1920
> # 开放文件浏览/传输（可重复；不指定则关闭）
> iflygo-client crossdesk host --server https://iflygo.example.com --file-root /srv/share
> # 启用音频（Linux 默认 PulseAudio/PipeWire；其他平台用 --audio-cmd）
> iflygo-client crossdesk host --server https://iflygo.example.com --audio
> # 可选 WebRTC 视频轨道（需要 ffmpeg；默认仍为 JPEG 帧通道）
> iflygo-client crossdesk host --server https://iflygo.example.com \
>   --video-codec vp8 --video-size 1280x720 --video-bitrate 2500
> # 硬件编码（仅 H.264，auto 自动探测；VP8 仍用软件编码）
> iflygo-client crossdesk host --server https://iflygo.example.com \
>   --video-codec h264 --video-hwaccel auto
> # 浏览器麦克风回传（显式开启）
> iflygo-client crossdesk host --server https://iflygo.example.com --mic
> # Wayland 抓屏（命令需向 stdout 输出 PNG/JPEG）
> iflygo-client crossdesk host --server https://iflygo.example.com \
>   --capture-cmd "grim -t png -"
> ```
>
> 文件传输仅限 `--file-root` 指定目录：路径穿越与符号链接被拒绝，
> 上传使用唯一文件名且不覆盖已有文件；可用 `--file-max-upload <MB>` 限制单文件大小。
> 支持目录浏览、文件/目录下载、文件/目录上传。
> 目录下载会先向浏览器预留子目录，需要浏览器选择本机目录（File System Access/OPFS）。
> 首次运行会自动注册设备，并生成 Ed25519 设备密钥（保存于
> `~/.config/iflygo/crossdesk-device.json`，权限 0600）；已有设备首次绑定密钥时
> 需要一次 `--password`，绑定后仅用密钥签名登录。
>
> 平台支持：Linux 需 X11 会话（XWayland 只能捕获 X11 窗口，无法捕获原生 Wayland 桌面）；
> Windows 使用 GDI + SendInput；macOS 需授予“屏幕录制/辅助功能”权限。
> 音频在 Linux 上默认使用 `parec`/`ffmpeg` 采集系统声音，其他平台可用
> `--audio-cmd` 指定输出 48kHz 双声道 s16le PCM 的采集命令。
> 麦克风回传默认关闭；开启后浏览器麦克风以 16kHz 单声道 PCM 发送到主机播放。
> Linux 默认使用 `pacat`/`aplay`；所有平台在安装 ffmpeg 时可回退到 `ffplay`，
> 或用 `--mic-play-cmd` 指定播放命令。
> 默认使用 IMA ADPCM（约 384 kbps），可用 `--audio-codec pcm` 切回 1.5 Mbps PCM。
>
> 视频轨道：`--video-codec vp8` 或 `h264` 时，Agent 通过 ffmpeg 编码并发送标准
> WebRTC 视频轨道，浏览器原生解码，带宽显著低于 JPEG；未启用时继续使用 JPEG 帧通道。
> Web 端的画质/帧率设置会按质量映射码率，并重启编码器使 30/60fps 立即生效。
> H.264 支持 `--video-hwaccel auto|nvenc|qsv|vaapi|videotoolbox` 硬件编码。
> H.264 模式为官方 CrossDesk 客户端互通预留，仍需真机兼容性回归。
> Wayland 可通过 `--capture-cmd "grim -t png -"` 等外部抓屏命令运行。
> Wayland 原生会话、Windows/macOS 原生音频采集仍需平台原生层；
> 官方 CrossDesk 客户端使用 WebRTC 视频，与本 Agent 的 JPEG 画面通道不互通
> （iFlyGo 内置 Web 客户端已适配）。
>
> 若要把 CrossDesk 全部能力原生并入 iFlyGo，实施阶段、许可证与验收标准见
> `docs/crossdesk-native-plan.md`。

### 移动客户端（Android / HarmonyOS 4）

带界面的 Android 客户端位于 `mobile/android/`，Go 核心位于 `mobile/`：

- **形态**：完整 VpnService/TUN 隧道（不是仅管理页面）
- **功能**：填写控制面地址 + enroll token → 注册 → 启动/停止 VPN → 状态/IP/日志
- **兼容性**：APK 可安装在 **HarmonyOS 4 / 4.2 及以下**（Android 兼容）；
  HarmonyOS NEXT（5.x）不兼容 Android APK，需要原生 ArkTS HAP（**当前未构建**）
- **构建**：`.github/workflows/android.yml` 自动执行
  `gomobile bind -target=android/arm,android/arm64,android/amd64,android/386`
  + `gradle assembleDebug`，Gradle 按 ABI 拆包并保留 universal APK
- **发布资产**：
  - `iflygo-android-armv7.apk`（armeabi-v7a，32 位 ARM）
  - `iflygo-android-arm64.apk`（arm64-v8a，64 位 ARM）
  - `iflygo-android-x86.apk` / `iflygo-android-x86_64.apk`（模拟器）
  - `iflygo-android-universal.apk`（全架构通用）
  - `iflygo-android.apk`（兼容旧名，等同 universal）
  - `iflygo-android-sha256.txt`（全部 APK 校验和）
- **下载**（按设备 ABI 选择，旧设备/不确定时用 universal）：
  ```bash
  PROXY="https://proxy.xiaonuo.live/proxy?url="
  BASE="https://github.com/iflyelf/iflygo/releases/latest/download"
  # 国内默认走代理；海外可改为 DOWNLOAD="$BASE"
  DOWNLOAD="${PROXY}${BASE}"

  # 32 位 ARM（armeabi-v7a）
  wget -q -c -O iflygo-android-armv7.apk "${DOWNLOAD}/iflygo-android-armv7.apk"
  # 64 位 ARM
  wget -q -c -O iflygo-android-arm64.apk "${DOWNLOAD}/iflygo-android-arm64.apk"
  # 不确定 ABI / 兼容旧下载名
  wget -q -c -O iflygo-android-universal.apk "${DOWNLOAD}/iflygo-android-universal.apk"
  ```
  当前为 debug 签名（可直接安装）；正式分发建议配置自有 release keystore 后重新签名。
- **本地构建**：见 `mobile/android/README.md`（需要 JDK 17、Android SDK 34、
  NDK 26.1、Gradle 8.7、gomobile）
- **HarmonyOS NEXT**：原生 HAP 的技术路线、`VpnExtensionAbility` 声明、
  NAPI/Nebula 数据面移植与签名要求见 `mobile/harmony/README.md`。
  当前环境缺少 HarmonyOS SDK/NDK 与华为签名材料，无法构建可安装 HAP；
  Android APK 不适用于 NEXT（5.x）。
- **使用**：
  1. 控制台「隧道 → 客户端」创建客户端，复制 enroll token；
  2. 安装 APK，填写控制面地址与 token，点「注册」；
  3. 点「启动」，允许 Android VPN 授权；
  4. 状态显示「运行中」，日志可查看 Nebula 输出。
- **参数下发**：服务端「设置 → 客户端下发」（DNS/MTU/interval）与「数据面 / TCP 中继」、
  「网络 → 编辑」、客户端「编辑」弹窗与路由页的参数会随 enroll/config 自动下发；
  VpnService 每 30 秒检查配置版本，IP/证书/DNS/MTU/路由变化会自动重启隧道，
  也可点「刷新」立即应用。
- **网络范围**：VpnService 只添加 overlay CIDR 与服务端下发的不安全路由；
  Nebula 自身 UDP 通过 `addDisallowedApplication` 排除，避免回环。
  当前版本不提供全局 0/0 代理；需要全局时须配合 socket protect/全隧道策略。

### Nginx / HTTPS 反向代理（可选）

参考 `deploy/nginx/iflygo.conf`，关键点：

- 必须转发 `Upgrade` / `Connection`，并给 `/api/liaison/ws`、`/api/agent/*` 设置较长
  `proxy_read_timeout`（Web SSH/桌面、Agent 长轮询）；
- 制品上传按需增大 `client_max_body_size`（示例 2g）；
- `server.external_url` 填 HTTPS 域名；`trusted_proxies` 加入 Nginx 地址；
- TCP 中继 8091 默认直连；若经 Nginx `stream` 转发，设置
  `TCP_RELAY_ADVERTISE=<域名>:8091`，确保客户端能连到该端口。

---

### 备份 / 升级 / 排障

**备份**（至少包含数据库与制品目录；CA/证书在数据库中）：

```bash
pg_dump -Fc -U iflygo iflygo > iflygo-$(date +%F).dump
tar -czf artifacts-$(date +%F).tar.gz -C /var/lib/iflygo artifacts
# SQLite：
sqlite3 /var/lib/iflygo/iflygo.db ".backup '/var/lib/iflygo/iflygo-$(date +%F).db'"
```

**升级**：替换二进制 → `systemctl restart iflygo-server`；Docker 用
`docker compose pull && docker compose up -d`。迁移在启动时自动执行；回滚时换回旧二进制/镜像。

**常见问题**：

- 页面打不开：默认端口是 **8090**（不是 8080）；确认 `server.host: 0.0.0.0` 与防火墙。
- 客户端连不上 TCP 中继：放通 8091/TCP；反向代理场景设置 `TCP_RELAY_ADVERTISE`；
  未设置 `tcp_relay.token` 时中继不校验令牌，建议设置并限制来源。
- Windows 客户端启动失败：使用 zip 包（含 wintun.dll），以管理员运行；
  确认 `dist\windows\wintun\bin\<arch>\wintun.dll` 与 exe 的相对位置。
- enroll 401：token 一次性/已过期，在页面重新生成。
- 多副本：必须使用 PostgreSQL（SQLite 不支持），并统一会话密钥策略
  （全部设置相同 `SESSION_SECRET`，或全部留空由数据库共享）与制品存储；
  CrossDesk 跨副本需共享 Redis，未启用时信令必须固定单副本。
  详见「方式一 → 10. 多服务端 / 高可用部署」。
- 数据面 443 与 Nginx 冲突：console 与 edge 分机部署，或使用不同 IP/端口。

---

## 📡 端口

| 端口 | 协议 | 用途 |
|---|---|---|
| 8090 | TCP | 控制面 Web/API（默认 `server.port`） |
| 8091 | TCP | TCP 中继（默认控制面端口 +1，可配置/关闭） |
| 443 | TCP/UDP | Edge 入口 / Nebula 数据面 |
| 6688 | UDP | Lighthouse / Relay（节点 `public_port`，示例值） |
| 80 | TCP | 可选：ACME HTTP-01 |
| 5432 / 6379 | TCP | 外部 PostgreSQL / Redis（不对外暴露） |

## 🧵 数据面与 TCP Relay

Nebula 原生只有 UDP。当网络**只允许 TCP**（UDP 全部被拦截）时，iflygo 在客户端
本地做一层「UDP 桥」，把 overlay 数据报封装进 TCP 隧道：

```
Nebula ──UDP──▶ 127.0.0.1:<随机端口>（本地桥）
                        │ TCP（长度前缀帧）
                        ▼
              iflygo-server: tcp-relay
                        │ UDP（每个隧道独立 socket）
                        ▼
              lighthouse / relay 真实 endpoint
```

### 三种数据面模式

| 模式 | 行为 | 适用场景 |
|---|---|---|
| `auto`（默认） | UDP 直连优先；连续无响应自动切 TCP 中继；直连恢复自动切回 | 绝大多数网络，兼顾性能与可达性 |
| `tcp` | 始终经 TCP 中继，不回落直连 | UDP 被完全封锁、或 UDP 时通时断 |
| `udp` | 仅原生 UDP，不使用中继 | 明确禁止中继/带宽受限 |

模式优先级：**命令行 > 客户端配置文件 > 服务端心跳下发 > 内置默认**。

### 零配置（推荐）

- 服务端默认自动监听「控制面端口 +1」的 TCP 中继，并把模式/地址/令牌随心跳下发。
- 客户端直接 `iflygo-client run` 即可：自动发现中继、自动判断是否需要 TCP。
- 页面路径：**设置 → 数据面 / TCP 中继**，可配置模式、监听地址、对外地址与共享令牌，保存即时生效。

服务端配置文件（可选，支持热加载）：

```yaml
tcp_relay:
  mode: auto            # auto / tcp / udp（下发给客户端作为默认）
  listen: ":8443"       # 留空 = 控制面端口 +1；off = 关闭
  advertise: ""         # 对外地址，留空按 external_url/请求 Host 自动推断
  token: "change-me"    # 可选共享令牌（客户端自动获取）
```

环境变量：`TCP_RELAY_MODE`、`TCP_RELAY_LISTEN`、`TCP_RELAY_ADVERTISE`、`TCP_RELAY_TOKEN`。

### 客户端参数下发（服务端页面）

所有客户端运行参数都可以在服务端页面配置，并随 enroll token / 配置刷新自动下发：

| 页面位置 | 配置项 | 下发方式 |
|---|---|---|
| 设置 → 客户端下发 | `client.dns`、`client.mtu`、`client.interval`、`client.dns_route`、`client.auto_nat`、`client.egress_exclude`（全局默认） | Bundle → `client.yaml` / 客户端 State |
| 隧道 → 参数下发 | 聚合全局默认 + 网络级 Nebula + 每主机覆盖；NAT 脚本预览/Agent 自动执行/全量出口默认路由 | 同上 |
| 设置 → 数据面 / TCP 中继 | `tcp_relay.mode`（客户端默认 auto/tcp/udp）、中继令牌 | Bundle `client.data_plane_mode` + 心跳 |
| 隧道 → 网络 → 编辑 | cipher、punch、relays、TUN、握手、日志、统计、网络 DNS/MTU | Nebula `config.yml` / Bundle DNS/MTU |
| 隧道 → 客户端 → 编辑 | 名称、IPv4/IPv6、分组、子网、**每主机 DNS/MTU/心跳/数据面/DNS 开关** | Bundle / State |
| 隧道 → 路由 → 编辑 | 不安全路由 CIDR、网关、权重 | `routes.json` / Nebula `unsafe_routes` |
| 隧道 → 客户端 | enroll token / 安装命令 | Bundle / State |

推荐入口：**隧道 → 参数下发**。该页把全局默认、网络级 Nebula、每主机覆盖
聚合到一个页面，所有编辑仍在弹窗内完成：

- **全局默认**：DNS、MTU、心跳、数据面模式、公网 DNS 主机路由；
- **网络级**：网络 DNS/MTU、cipher、punch、relays、TUN、握手、日志、统计等；
- **每主机**：DNS/MTU/心跳/数据面/DNS 开关/DNS 主机路由与 IP；
- **网关 NAT 脚本**：按当前网络与公网 DNS 生成转发 + `MASQUERADE` 脚本。

每台主机都可以在「隧道 → 客户端 → 编辑」弹窗中单独覆盖参数：

- **服务端 DNS**：跟随网络/全局、启用、关闭三态；关闭后 Bundle 不下发 DNS；
- **DNS**：覆盖网络级与全局 DNS；
- **公网 DNS 主机路由**：跟随全局、启用、关闭三态；
- **DNS 网关**：可单独覆盖网络级 DNS 网关（多网关场景）；
- **MTU**：0 表示跟随网络/全局；
- **心跳间隔**：如 `30s`，留空跟随默认；
- **数据面模式**：auto / tcp / udp，留空跟随默认。

### 公网 DNS 走 VPN（主机路由 + 网关 NAT）

如果客户端 DNS 填的是公网解析器（如 `8.8.8.8`），默认情况下该流量不会进入
VPN。开启 **公网 DNS 主机路由** 后：

1. 服务端为每个不在 overlay 网段内的 DNS 生成 `/32`（IPv6 为 `/128`）主机路由；
2. 路由网关按 **网络 DNS 网关 > 默认路由 > `gateway` 角色节点 > 网络网关 > 任意服务端节点** 选择；
3. 路由同时写入客户端 `routes.json` 与 Nebula `unsafe_routes`，Android/CLI 均生效；
4. 在 **隧道 → 参数下发 → DNS NAT / 全量出口** 中可先预览脚本，再选择：
   - **手动执行**：复制脚本到网关节点以 root 执行；
   - **Agent 自动执行**：选择已安装 Agent 的主机（留空则按网关节点 `public_host` 自动匹配），
     服务端创建并立即启动命令任务，Agent 下一次心跳自动执行；
5. 网关角色节点的部署包（ServerNodeBundle）会直接携带 NAT 脚本；
6. 只要网关节点已安装 Agent，服务端会自动应用 NAT：
   - Agent 注册成功后**立即触发**一次对账，之后每分钟巡检；
   - 无需手工点击，NAT 与 Agent 安装流程自动衔接；
   - 网关离线/恢复时自动切换，并递增客户端 `config_rev` 让客户端自动拉取新网关；
   - 失败任务按 10 分钟退避自动重试，默认最多 5 次；达到上限后停止并告警；
   - 告警写入审计日志（`gateway.nat_failed` / `gateway.nat_recovered`），
     可配置 `client.auto_nat_webhook` POST JSON；参数下发页展示重试次数与最近错误；
7. 执行后客户端解析公网域名即可正常走 overlay 网关；
8. 脚本会开启转发、放行 overlay → DNS 的 FORWARD，并对回包做 `MASQUERADE`。

**多网关显式选择**：网络编辑弹窗与客户端编辑弹窗均新增「DNS 网关（overlay IP）」，
可分别指定网络级/每主机公网 DNS 主机路由的下一跳；留空自动选择。该字段影响
DNS 主机路由与全量出口的下一跳；不会修改已有路由表条目。

**网关健康检查与自动切换**：服务端通过网关节点 `public_host` 匹配 Agent，读取
`agents.status`；显式网关离线时自动切换到下一个健康网关，全部离线时保留最后候选
并在恢复后自动重建 NAT。服务节点列表会展示 `online / unknown / offline` 健康状态。

**全量公网出口**：网络编辑弹窗新增「出口模式」：
- `off`：关闭；
- `dns`：仅公网 DNS；
- `full`：全量公网出口。

全量出口不会下发单一 `0.0.0.0/0`，而是按排除策略拆分公网前缀：
- 自动排除 RFC1918 内网、回环、链路本地、CGNAT、组播、保留地址；
- 自动排除 overlay 网段；
- 自动排除控制面 `external_url` 解析到的地址（也可在 `client.egress_exclude` /
  网络「全量出口排除网段」中追加）；
- 网关 NAT 脚本同时写入 `RETURN` 规则，避免对排除网段做源 NAT。

这样全量出口只会把**公网流量**送入隧道，内网、控制面、局域网访问保持直连。

> Agent 自动执行需要：`agent.allow_exec_mode=true`，且目标主机已安装并在线运行 Agent。
> 手动模式仍可直接复制脚本执行。
>
> 网关需具备出公网能力；脚本按 iptables 通用语法生成，Debian/Ubuntu 可用
> `iptables-persistent`、RHEL/CentOS 可用 `iptables-services` 持久化。
> 若 DNS 本身在 overlay 网段内（如 `10.77.0.1`），无需主机路由与 NAT。

全局/网络/主机级参数保存后会自动递增客户端 `config_rev`，客户端下一次心跳自动拉取。

优先级：

1. **主机级覆盖** > **网络级** > 全局「客户端下发」默认值；
2. **命令行参数** 优先于 `client.yaml`；
3. `client.yaml` 由服务端自动写入，优先级高于心跳自动发现；
4. 页面所有创建/编辑操作均在弹窗中完成，不再在列表页展开表单；
5. 修改主机 IP 后服务端会自动重新签发证书、更新 IPAM 绑定并递增 `config_rev`；
6. 修改页面后，客户端心跳/`config` 拉取会自动更新 `client.yaml`、证书与 Nebula 配置：
   - CLI/服务端安装的客户端：检测到 IP/证书变化会自动重启 overlay；
   - Android 客户端：VpnService 每 30 秒检查一次配置版本，有更新会自动重启隧道，
     也可以点「刷新」立即应用；无需手工修改任何客户端文件。

> **DNS 建议填 overlay 内可达的解析器**（如 `10.77.0.1`）。Android VpnService 会把该 DNS
> 下发给系统；由于 VPN 只接管 overlay CIDR 与不安全路由，公网 DNS 能否访问取决于
> 网关是否提供转发/NAT。若不需要服务端 DNS，可在主机编辑弹窗中选择「关闭服务端 DNS」。

### 客户端配置文件（支持热加载）

默认路径 `<state-dir>/client.yaml`（可用 `--config` 或 `IFLYGO_CLIENT_CONFIG` 指定）：

```yaml
interval: 30s                # 服务端 client.interval
data_plane:
  mode: auto                 # 服务端 tcp_relay.mode
  tcp_relay: ""              # 服务端下发的可达地址
  tcp_relay_token: ""        # 服务端下发的令牌
```

> 该文件默认由 `enroll`/`config` 自动生成；如需本地覆盖，可直接编辑（约 2 秒热加载），
> 但下一次服务端配置刷新会用下发值覆盖。命令行参数优先级最高。

修改后约 2 秒内自动生效；数据面模式变化会自动重启 overlay（隧道短暂重连），
心跳间隔变化立即生效。

命令行仍可临时覆盖：

```bash
iflygo-client run --data-plane tcp
iflygo-client run --tcp-relay relay.example.com:8443 --tcp-relay-token change-me
iflygo-client run --tcp-relay off   # 等价 --data-plane udp
```

### 服务端配置文件热加载

`iflygo-server -c etc/config.yaml` 会每 3 秒检查文件变化：

- `tcp_relay`：即时重建监听并生效；
- 其它 section（数据库、监听端口、Redis 等）：日志提示「需重启生效」；
- 页面已保存的 `tcp_relay.*` 优先级更高，文件变更不会覆盖页面配置。

### 原理与安全

- 客户端把 Nebula `static_host_map` 与 `relay.relays` 中每个真实上游 `host:port`
  改写为本地桥端口；桥用「4 字节大端长度 + 载荷」帧写入 TCP 隧道；服务端按握手目标
  建立独立 UDP socket 转发，响应原路返回。纯 overlay IP（无端口）条目原样保留。
- 本地桥默认直连 UDP（与原生等价）；只有判定直连不可用时才启用 TCP，
  避免长期承担额外一跳与 TCP 队头阻塞的代价。
- `token` 非空时服务端用常量时间比较校验握手令牌，客户端通过已认证心跳自动获取；
  未设置令牌时启动会打印告警，建议用防火墙限制来源。

## 🚀 发布流程

- 推 tag `v*` 触发：Docker 多架构发布（Docker Hub + 华为云 SWR）+ 全平台二进制 Release
- Windows 发布包（zip）内置 `wintun.dll`，解压即用
- Android APK（armv7 / arm64 / x86 / x86_64 / universal）由 `android.yml` 构建；手动触发/tag 时附加到 Release
- `workflow_dispatch` 手动触发构建
- `update-version.yml` 每天检测 Nebula / upgrade_mgr / grdp / CrossDesk Web Client 上游并自动开 PR

## 🔗 上游子模块同步

本项目以 git 子模块引用上游，跟随其改动：

| 子模块 | 路径 | 用途 | 跟随方式 |
|---|---|---|---|
| Nebula | `third_party/nebula`（`go.mod replace`） | 数据面引擎 | 自动：检测最新 release → 更新子模块 + go.mod + `NEBULA_VERSION` → 开 PR；master 未发布 tag 的新提交另行开 draft PR；`scripts/patch_nebula.py` 修复 disabledTun 的测试 data race（幂等） |
| upgrade_mgr | `third_party/upgrade_mgr` | 控制面/前端/CI 对齐参考 | 自动更新子模块并重新注入前端开 PR；Go 功能按 diff 手动移植（其 `internal/` 不可跨模块导入） |
| grdp | `third_party/grdp`（`go.mod replace`） | Web RDP 客户端 | 自动：跟踪最新 release；master 未发布 tag 的新提交开 draft PR；子模块 + `scripts/patch_grdp.py` 构建时应用补丁（移除 CGO `import "C"`、删除 broken VNC `client/rfb.go`，以支持 `CGO_ENABLED=0`） |
| CrossDesk Web Client | `third_party/crossdesk-web-client` | 内嵌 Web 远控（`web/crossdesk`） | 自动：跟踪 main → 子模块 + `scripts/sync_crossdesk_web.py` 三方合并 → 开 PR；冲突时失败，需人工解决 |

> 完整的上游能力对照（含 CrossDesk Server、Coturn、Pion 等外部服务/核心库）见
> [`docs/upstreams.md`](docs/upstreams.md)。

**手动同步命令：**

```bash
# 克隆时初始化子模块
git clone --recurse-submodules https://github.com/iflyelf/iflygo.git

# 更新 Nebula 到指定 tag（或最新 release）
cd third_party/nebula && git fetch --depth 1 origin tag v1.11.1 && git checkout v1.11.1 && cd ../..
go mod edit -require="github.com/slackhq/nebula@v1.11.1" && go mod tidy
git add third_party/nebula go.mod go.sum NEBULA_VERSION && git commit

# 更新 upgrade_mgr 到最新 main（仅作参考）
cd third_party/upgrade_mgr && git fetch --depth 1 origin main && git checkout FETCH_HEAD && cd ../..
git add third_party/upgrade_mgr && git commit

# 更新 grdp 到最新（上游 2018 年已停更，通常无需更新）
cd third_party/grdp && git fetch --depth 1 origin master && git checkout FETCH_HEAD && cd ../..
python3 scripts/patch_grdp.py third_party/grdp   # 重新应用 iflygo 补丁
git add third_party/grdp && git commit

# 更新 CrossDesk Web Client 并三方合并（保留 PCM/麦克风/原生帧补丁）
cd third_party/crossdesk-web-client && git fetch --depth 1 origin main && git checkout FETCH_HEAD && cd ../..
python3 scripts/sync_crossdesk_web.py
node --check web/crossdesk/web_client.js
git add third_party/crossdesk-web-client web/crossdesk
git commit
```

> 升级 Nebula / grdp / CrossDesk Web Client 后如遇编译/行为不兼容，CI 会在 PR 中
> 暴露，请审查后合并。CrossDesk 同步脚本检测到冲突会写入冲突标记并失败，
> 解决后手动更新 `web/crossdesk/.upstream-commit` 再提交。
> 注：grdp 子模块在克隆后是未打补丁的原始代码，**编译前必须运行 `make prepare`**（应用 grdp 补丁 + 前端注入）；CI/Docker 已自动执行。

## 🔐 安全

凭据（Docker Hub / 华为云 SWR）只存放于 GitHub Actions Secrets，**不写入代码**。

## 📄 许可证

[MIT](./LICENSE)
