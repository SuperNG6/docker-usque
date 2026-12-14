
# docker-usque

基于 [usque](https://github.com/Diniboy1123/usque) 的 Docker 镜像，用来在容器中运行 Cloudflare WARP / ZeroTrust MASQUE 代理。

- Docker Hub：`superng6/usque`
- 支持：`socks`（SOCKS5）、`http-proxy`（HTTP CONNECT）、`l4-socks`、`l4-http-proxy`、`nativetun`、`portfw`、`register`、`enroll`、`account`

---
```
GitHub：https://github.com/SuperNG6/docker-usque

Docker Hub：https://hub.docker.com/r/superng6/usque
```

## 镜像信息

```bash
# 拉取镜像
docker pull superng6/usque:latest
# 或
docker pull ghcr.io/superng6/usque:latest
```

## 自动构建与补发

每天 04:00 UTC 检查上游最新稳定标签（`vX.Y.Z`）。Docker Hub 和 GHCR 都提供以下镜像。

| 变体 | 固定版本示例 | 最新稳定版 | 额外软件包 |
|---|---|---|---|
| lite | `v5.0.0` | `latest` | 无 |
| tun | `v5.0.0-tun` | `tun` | `iproute2`、`tzdata` |

两个变体共享 Go 交叉编译结果，支持 `linux/amd64`、`linux/amd64/v2`、`linux/amd64/v3`、`linux/arm64`、`linux/arm/v6` 和 `linux/arm/v7`。定时任务核对两个仓库的镜像摘要和平台，优先从完整的镜像补齐另一端。两端都缺少完整镜像时才构建对应变体。若两端完整但摘要冲突，任务会停止，需确认版本后手动强制重建。

在 **Actions → 构建 usque Docker 镜像 → Run workflow** 中可以手动运行。

- 默认强制重建。留空 `ref` 使用最新稳定版，指定历史稳定标签仅发布对应版本，保留 `latest` 和 `tun`。
- 补发历史版本时，填写版本号（例如 `v4.3.0`）并取消勾选 `force_rebuild`。如果镜像已经完整，只检查并补发缺失的 GitHub Release。
- 分支、提交及非稳定标签始终构建，使用 `ref-<名称>` 和 `ref-<名称>-tun`（斜杠替换为短横线），不创建 Release。

在本地用 Bake 同时构建两个 AMD64 镜像并检查启动情况，无需登录镜像仓库。

```bash
USQUE_REF=v5.0.0 IMAGE_TAG=local DOCKER_IMAGE=usque GHCR_IMAGE=usque-mirror \
  docker buildx bake --set '*.platform=linux/amd64' --load
docker run --rm usque:local --help
docker run --rm usque:local-tun --help
```

---

## docker-compose 示例（参考格式）

复制保存为 `docker-compose.yml`：

```yaml
services:
  # SOCKS5 代理（默认 0.0.0.0:1080）
  usque-socks:
    image: superng6/usque:latest
    container_name: usque-socks
    restart: unless-stopped
    environment:
      - USQUE_MODE=socks           # 运行模式：socks / http-proxy / l4-socks / l4-http-proxy / nativetun / portfw / enroll / register
      - USQUE_MTU=1320             # 低于 1280 时隧道内 IPv6 不可用；留空则使用上游默认 1280
      - USQUE_CONFIG=/app/config.json
      - USQUE_BIND=0.0.0.0
      - USQUE_PORT=1080
      - USQUE_USER=
      - USQUE_PASS=
      - USQUE_SNI=
      - USQUE_JWT=
      - USQUE_DEVICE_NAME=
      - USQUE_DNS=1.1.1.1 1.0.0.1  # 可选：多个 DNS 用空格分隔（仅代理/portfw 模式有效）
      - USQUE_HTTP2=false           # true：通过 TCP/HTTP2 连接（QUIC 被屏蔽时使用）
      - USQUE_IPV6=false            # true：使用 IPv6 端点连接 MASQUE
      - USQUE_INSECURE=false        # true：跳过 TLS 验证（仅配合 USQUE_HTTP2=true 使用）
    volumes:
      - ./usque_data:/app
    ports:
      - 1080:1080

  # HTTP CONNECT 代理（默认 0.0.0.0:8000）
  usque-http:
    image: superng6/usque:latest
    container_name: usque-http
    restart: unless-stopped
    environment:
      - USQUE_MODE=http-proxy
      - USQUE_MTU=1320             # 低于 1280 时隧道内 IPv6 不可用；留空则使用上游默认 1280
      - USQUE_CONFIG=/app/config.json
      - USQUE_BIND=0.0.0.0
      - USQUE_PORT=8000
      - USQUE_USER=
      - USQUE_PASS=
      - USQUE_SNI=
      - USQUE_DNS=1.1.1.1 1.0.0.1
      - USQUE_HTTP2=false
      - USQUE_INSECURE=false
    volumes:
      - ./usque_data:/app
    ports:
      - 8000:8000

  # L4 SOCKS5 代理（TCP-only，更轻量；示例使用宿主机 1081，避免和 usque-socks 冲突）
  usque-l4-socks:
    image: superng6/usque:latest
    container_name: usque-l4-socks
    restart: unless-stopped
    environment:
      - USQUE_MODE=l4-socks
      - USQUE_CONFIG=/app/config.json
      - USQUE_BIND=0.0.0.0
      - USQUE_PORT=1080
      - USQUE_USER=
      - USQUE_PASS=
      - USQUE_DNS=1.1.1.1 1.0.0.1
    volumes:
      - ./usque_data:/app
    ports:
      - 1081:1080

  # TUN 模式（高级用法，需要 /dev/net/tun 和 NET_ADMIN）
  usque-tun:
    image: superng6/usque:latest
    container_name: usque-tun
    restart: "no"
    environment:
      - USQUE_MODE=nativetun
      - USQUE_CONFIG=/app/config.json
      - USQUE_PERSIST=false        # true：启用 nativetun --persist（退出后保留 TUN 接口）
      - USQUE_INTERFACE_NAME=      # 可选：自定义 TUN 网卡名称（如 warp0）
    volumes:
      - ./usque_data:/app
    cap_add:
      - NET_ADMIN
    devices:
      - /dev/net/tun:/dev/net/tun
```

> 说明：默认模式为 `socks`，无需额外设置；`/app/config.json` 不存在时会自动 `register -a`（默认同意 ToS）并保存配置。

---

## 首次启动（推荐流程）
复制最小化配置到compose中，不启动
```
  usque:
    image: superng6/usque
    restart: unless-stopped
    environment:
      - USQUE_PORT=1080            # 对外监听端口（socks 默认 1080）
      - USQUE_DEVICE_NAME=yourvps   # 设备名（可选）
    volumes:
      - ./usque_data:/app # 配置文件一定要挂载到本地
```
### 1）个人 WARP 直接启动（自动注册）

直接启动容器即可，entrypoint 检测到 `/app/config.json` 不存在时会自动执行 `register -a`，注册完成后继续以 SOCKS5 模式运行：

```bash
docker compose up -d usque
```

首次启动会自动完成注册并写入 `./usque_data/config.json`，随后直接以 SOCKS5 模式运行（监听 `0.0.0.0:1080`）。

### 2）需要 Zero Trust 时再“升级”

准备好 Zero Trust 的 **team token** 后执行（尽量在拿到 token 后立即使用）：
token申请地址，你得有自己的team，如果看不懂可以网上搜教程，这块我不多赘述，复杂，只推荐本身就有team账户的人使用，上一步申请的个人账号就足够用了。

https://web--public--warp-team-api--coia-mfs4.code.run

```bash
docker compose run --rm -e USQUE_JWT='<team-token>' usque register -a
```
成功后会更新 `config.json`，随后容器继续按原模式使用 Zero Trust 配置。


---

## 启动与使用

### 启动 SOCKS5 代理

```bash
docker compose up -d usque-socks
```

默认：

* 监听：`0.0.0.0:1080`
* 若设置了 `USQUE_USER` / `USQUE_PASS`，连接地址类似：`socks5://user:pass@127.0.0.1:1080`

测试：

```bash
# 无认证
curl -x socks5://127.0.0.1:1080 https://cloudflare.com/cdn-cgi/trace

# 有认证
curl -x socks5://user:pass@127.0.0.1:1080 https://cloudflare.com/cdn-cgi/trace
```

### 启动 HTTP 代理

```bash
docker compose up -d usque-http
```

默认：

* 监听：`0.0.0.0:8000`

测试：

```bash
curl -x http://127.0.0.1:8000 https://cloudflare.com/cdn-cgi/trace
# 有认证
curl -x http://user:pass@127.0.0.1:8000 https://cloudflare.com/cdn-cgi/trace
```

### 启动 L4 代理（TCP-only）

L4 模式跳过完整用户态网络栈，适合只需要 TCP 代理的场景。使用上游原生命令名：

```yaml
environment:
  - USQUE_MODE=l4-socks       # L4 SOCKS5
  # 或
  - USQUE_MODE=l4-http-proxy  # L4 HTTP CONNECT
```

L4 模式复用 `USQUE_BIND`、`USQUE_PORT`、`USQUE_USER`、`USQUE_PASS`、`USQUE_DNS`，并支持 `USQUE_INSECURE=true` 透传上游 `--insecure`。上游 L4 子命令不支持 `-s`、`-m`、`--http2`，因此不会使用 `USQUE_SNI`、`USQUE_MTU`、`USQUE_HTTP2`。

### 启动 TUN 模式（可选）

```bash
docker compose run --rm --service-ports usque-tun
```

* 需要宿主机支持 `/dev/net/tun` 并且允许 `NET_ADMIN`
* 路由/防火墙如何配置参考上游 usque 文档

---

## 账号管理 / 绑定 WARP+ License（account）

上游的 `account` 子命令可直接透传，用于查看账号、绑定或解绑 License（需要已有 `config.json`，不会触发自动注册）：

```bash
docker compose run --rm usque-socks account info            # 查看账号信息
docker compose run --rm usque-socks account set <LICENSE-KEY>   # 绑定 WARP+ License
docker compose run --rm usque-socks account devices         # 查看同一 License 下的设备
```

---

## 刷新 IP / 更新配置（enroll）

ZeroTrust 下如果 IPv4/IPv6 变更，可用 `enroll` 更新现有 `config.json`：

```bash
docker compose run --rm -it usque-socks enroll
```

然后重启代理：

```bash
docker compose up -d usque-socks usque-http
```

---

## 环境变量一览

| 变量名                 | 说明                                                                           | 默认值                |
| ------------------- | ---------------------------------------------------------------------------- | ------------------ |
| `USQUE_MODE`        | 运行模式：`socks` / `http-proxy` / `l4-socks` / `l4-http-proxy` / `nativetun` / `portfw` / `enroll` / `register` | `socks`            |
| `USQUE_CONFIG`      | 配置文件路径                                                                       | `/app/config.json` |
| `USQUE_JWT`         | ZeroTrust team token（首次无配置时自动走 `register -a --jwt`）                          | 空                  |
| `USQUE_DEVICE_NAME` | 注册时设备名称（`register -n`）                                                       | 空                  |
| `USQUE_SNI`         | 自定义 SNI（仅 `socks/http-proxy/nativetun/portfw` 生效，L4 模式不支持）                         | 空                  |
| `USQUE_BIND`        | 代理绑定地址（socks/http-proxy/l4-socks/l4-http-proxy）                                                     | `0.0.0.0`          |
| `USQUE_PORT`        | 代理端口（socks/l4-socks 默认 1080，http-proxy/l4-http-proxy 默认 8000）                                       | 视模式而定              |
| `USQUE_USER`        | 代理用户名（仅支持一个 user:pass）                                                       | 空                  |
| `USQUE_PASS`        | 代理密码                                                                         | 空                  |
| `USQUE_MTU`         | MTU值（仅 `socks/http-proxy/nativetun/portfw` 生效，L4 模式不支持 `-m`）                                                                        | 空                  |
| `USQUE_HTTP2`       | 设为 `true` 时通过 TCP/HTTP2 连接（仅 `socks/http-proxy/nativetun/portfw` 生效）                    | `false`            |
| `USQUE_IPV6`        | 设为 `true` 时向连接模式传递 `--ipv6`，使用 IPv6 端点连接 MASQUE（包括 L4 模式）                       | `false`            |
| `USQUE_INSECURE`    | 设为 `true` 时跳过 TLS 证书验证（普通模式配合 `USQUE_HTTP2` 使用；L4 模式直接透传 `--insecure`；仅在信任的网络中使用）                   | `false`            |
| `USQUE_PERSIST`     | 设为 `true` 时在 `nativetun` 模式启用 `--persist`（退出后保留 TUN 接口）                             | `false`            |
| `USQUE_INTERFACE_NAME` | 自定义 `nativetun` 的 TUN 网卡名称（对应上游 `-n/--interface-name`）。注意上游文档里的 `USQUE_IFACE` 是传给 connect/disconnect 钩子的只读变量，不能用来改名 | 空 |
| `USQUE_DNS`         | 代理使用的 DNS，**空格分隔多个**（仅 `socks/http-proxy/l4-socks/l4-http-proxy/portfw` 有效，例如 `1.1.1.1 1.0.0.1`）    | 空                  |
| `USQUE_BANNER`      | 设为 `false` 时关闭启动 Banner                                              | `true`             |

---

## 错误配置回退

入口脚本会尽量让容器以可用默认值启动，而不是把明显错误的环境变量传给上游命令：

* `USQUE_MODE` 无效时回退到 `socks`
* `USQUE_PORT` 无效时按模式回退：`socks/l4-socks=1080`，`http-proxy/l4-http-proxy=8000`
* 布尔变量只接受 `true` / `false`，无效值会回退默认值
* 只设置 `USQUE_USER` 或只设置 `USQUE_PASS` 时禁用代理认证
* L4 模式会忽略不支持的 `USQUE_SNI`、`USQUE_MTU`、`USQUE_HTTP2`
* `USQUE_MTU` 无效（非数字、0 或超过 65535）时回退为 `1320`；小于 1280 时保留但给出警告（隧道内 IPv6 会失效，双栈域名可能连不上）
* `portfw` 会忽略 `USQUE_BIND`、`USQUE_PORT`、`USQUE_USER`、`USQUE_PASS`（上游无对应参数，端口映射用 `-L/-R`）
* `nativetun` 缺少 `/dev/net/tun` 时回退到 `socks`

这些回退只处理容器环境变量。已有 `config.json` 内容损坏时仍由上游 `usque` 报错，避免入口脚本擅自覆盖注册配置。

---

## 启动 Banner

容器启动时会在日志中打印简短 Banner，展示镜像版本、变体、运行模式、监听地址、认证状态、DNS、传输方式等排障信息。普通隧道模式还会展示 SNI、MTU 等字段：

```text
========================================
 docker-usque
 version   : v2.0.0, variant=lite
 mode      : l4-socks
 config    : /app/config.json
 listen    : 0.0.0.0:1080
 auth      : enabled
 dns       : 1.1.1.1 1.0.0.1
 transport : quic
========================================
```

`version` 和 `variant` 由 Dockerfile 在 runtime 阶段根据 `USQUE_REF` 和 `BUILD_VARIANT` 写入。Banner 不会打印 `USQUE_PASS`、`USQUE_JWT`、私钥、token 或 license。

---

## 使用 IPv6 连接 MASQUE

在容器可访问 IPv6 网络且配置中有相应端点地址时，设置 `USQUE_IPV6=true` 即可将上游 `--ipv6` 传给 `socks`、`http-proxy`、`l4-socks`、`l4-http-proxy`、`nativetun` 或 `portfw`：

```yaml
environment:
  - USQUE_IPV6=true
```

此选项选择容器到 MASQUE 端点的 IPv6 连接，不控制隧道内部的 IPv6 流量。使用 HTTP/2 时，还需在配置中设置 `endpoint_h2_v6`。

---

## TCP/HTTP2 模式（QUIC 被屏蔽时使用）

上游 v2.0.0 新增 TCP/HTTP2 回退支持。当 QUIC（UDP）被防火墙屏蔽时，可通过 `USQUE_HTTP2=true` 切换为 TCP 连接：

```yaml
environment:
  - USQUE_HTTP2=true       # 使用 TCP/HTTP2 代替 QUIC/HTTP3
  - USQUE_INSECURE=true    # 可选：跳过 TLS 验证（仅限受信任网络）
```

配置文件中可手动指定 HTTP2 端点（留空则使用内置默认值 `162.159.198.2`）：

```json
{
  "endpoint_h2_v4": "162.159.198.2",
  "endpoint_h2_v6": ""
}
```

> 注意：`USQUE_INSECURE=true` 会关闭 TLS 证书验证，存在中间人攻击风险，仅在遇到证书问题时临时使用。

---

## 注意事项

* 本地到代理的 SOCKS/HTTP 链路**不加密**，不要在公网裸奔暴露端口，建议：

  * 只在内网使用，或
  * 启用 `USQUE_USER` / `USQUE_PASS`，并配合防火墙限制来源
* 删除 `usque_data` 文件夹会丢失注册信息，需要重新 `register`
* usque 自身的用法、参数细节请参考上游仓库文档
