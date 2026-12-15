# 上游项目与能力对照

iFlyGo 的定位是**能力整合者**：自研控制面负责身份、权限、策略、组网、审计与调用编排，
上游项目作为可替换的能力引擎。上游按集成方式分为三类：

| 类型 | 说明 | 更新方式 |
|---|---|---|
| Git 子模块 | 源码直接参与构建/嵌入 | `update-version.yml` 自动开 PR |
| Go module | 通过 `go.mod` 引入的库 | 随代码升级，Nebula 由工作流自动跟进 |
| 外部镜像/二进制 | Docker 镜像或官方 Release，不链接进二进制 | 按版本/镜像标签部署，当前不自动跟踪 |

## 子模块与外部服务

| 上游 | 集成方式 | iFlyGo 中使用的能力 | 自动更新 |
|---|---|---|---|
| [slackhq/nebula](https://github.com/slackhq/nebula) | `third_party/nebula` 子模块 + Go module | Overlay 数据面：TUN、P2P 打洞、lighthouse 发现、relay 中继、edge 承载、证书/PKI、加密传输 | ✅ 跟踪最新 Release；master 未发布 tag 的新提交开 draft PR |
| [iflyelf/upgrade_mgr](https://github.com/iflyelf/upgrade_mgr) | `third_party/upgrade_mgr` 子模块（前端源码；Go 逻辑按 diff 移植） | 控制台：主机清单、组件/制品、升级任务与灰度、租户/RBAC、服务组、审计、AI/MCP；iFlyGo 注入隧道/CrossDesk/Liaison 视图 | ✅ 跟踪 main，更新子模块并重新注入前端 |
| [tomatome/grdp](https://github.com/tomatome/grdp) | `third_party/grdp` 子模块（构建时打补丁） | Liaison Web RDP：RDP 协议、画面渲染、键鼠输入；补丁移除 CGO 与不可用 VNC 代码 | ✅ 跟踪最新 Release/Tag；master 未发布 tag 的新提交开 draft PR |
| [kunkundi/crossdesk-web-client](https://github.com/kunkundi/crossdesk-web-client) | `third_party/crossdesk-web-client` 子模块 → 三方合并到 `web/crossdesk` | 浏览器远控：WSS 信令、WebRTC 画面/音频、键鼠/触控、剪贴板、文件传输、分辨率/多屏、TURN 凭据；iFlyGo 补丁增加 PCM 音频、麦克风回传、原生帧渲染、join ticket | ✅ 跟踪 main，三方合并并保留 iFlyGo 补丁 |
| [kunkundi/crossdesk](https://github.com/kunkundi/crossdesk) | 官方桌面/移动客户端 Release（不链接） | 官方客户端兼容目标：桌面墙、文件、音频、多显示器、可信设备、CLI/MCP 等官方能力；与原生 Go 信令/Agent 互通 | ⚠️ 按官方 Release 手动升级/验证 |
| [kunkundi/crossdesk-server](https://github.com/kunkundi/crossdesk-server) | 可选 Docker 镜像（`deploy/docker/crossdesk`） | 外部 CrossDesk Server：WSS 信令、设备身份/密码、在线状态、TURN 临时凭据；与 iFlyGo 原生 Go 信令二选一 | ⚠️ 按镜像标签部署，当前不自动跟踪 |
| [coturn/coturn](https://github.com/coturn/coturn) | Docker 镜像 / 系统服务 | TURN/STUN 中继：CrossDesk 与 WebRTC 的 UDP/TCP/TLS 媒体兜底，HMAC 临时凭据 | ⚠️ 按镜像/发行版版本部署，当前不自动跟踪 |

## 核心 Go 库（非服务）

| 上游 | 用途 |
|---|---|
| [pion/webrtc](https://github.com/pion/webrtc) | 纯 Go Agent 的 WebRTC DataChannel、VP8/H.264 视频轨道、音频轨道 |
| [nhooyr.io/websocket](https://github.com/coder/websocket) | CrossDesk 原生信令、Liaison WebSocket 桥接 |
| [modernc.org/sqlite](https://gitlab.com/cznic/sqlite) | SQLite 驱动（纯 Go，支持静态编译） |
| [minio-go](https://github.com/minio/minio-go) / 阿里云 OSS SDK | 制品 S3/OSS 存储 |
| [purego](https://github.com/ebitengine/purego) / xgb | macOS CoreGraphics、Linux X11 屏幕采集（无 CGO） |

## CrossDesk 两种信令模式

- **原生 Go 信令（默认能力）**：由 iFlyGo 提供 WSS、设备/密码、在线状态、TURN 凭据、
  `session_ticket`；启用共享 Redis 后可跨 console 副本。此时不需要
  `crossdesk-server` 镜像。
- **外部 CrossDesk Server**：通过 `deploy/docker/crossdesk` 部署官方镜像，适合需要
  官方服务端完整管理面/兼容性验证的场景。iFlyGo 只做入口、配置与状态探活，不在
  二进制中链接该服务。

## 自动同步边界

- 所有 Git 子模块均由 `.github/workflows/update-version.yml` 每天检查并开 PR，不直接合并：
  Nebula/grdp 先跟 release，master 上未发布 tag 的提交另开 **draft PR**；
  upgrade_mgr/CrossDesk Web Client 直接跟 main。上游 Go 侧逻辑变更仍需按 diff 人工移植。
- CrossDesk Web Client 的 `web/crossdesk` 是**带本地补丁的嵌入副本**，不是符号链接；
  同步脚本为 `scripts/sync_crossdesk_web.py`，冲突时工作流失败，需要人工解决。
- CrossDesk 官方客户端/服务端与 Coturn 以镜像或 Release 形式消费，升级前需做
  信令/媒体兼容性回归；它们不参与 `iflygo-server` 静态二进制构建。
