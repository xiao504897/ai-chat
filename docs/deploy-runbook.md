# ai-chat 部署 Runbook（10 步重装）

> 目标：空机器 → 公网可对话，30 分钟内完成。
> 维护规则：每条命令后必须跟判据；配置（.env / sshd / ufw / journald）手工改，
>            代码走 git pull，两条路分开验收。

## 前置（不在 10 步内）
- SSH key 在手；云控制台 VNC 可登录（**唯一带外兜底**）
- 公网 IP：47.88.100.79；服务器：Ubuntu 22.04 / 2C2G

| # | 步骤 | 命令 | 判据 | 失败怎么办 |
| :-- | :--- | :--- | :--- | :--- |
| 1 | 时区 + swap 2G | `timedatectl set-timezone Asia/Shanghai`<br>`fallocate -l 2G /swapfile && chmod 600 /swapfile && mkswap /swapfile && swapon /swapfile`<br>写入 `/etc/fstab` 一条 swap 行 | `free -h` 的 Swap 显示 `2.0Gi`；`swapon --show` 有 `/swapfile` | Swap 行不见 → 查 `/etc/fstab` 是否写错；`swapon: read swap header failed` → 重跑 `mkswap` |
| 2 | `vm.swappiness=10` | 在 `/etc/sysctl.d/99-sysctl.conf` 加一行 | `sysctl vm.swappiness` 输出 `= 10` | 输出不是 10 → 说明有更靠后的 `sysctl.d` 文件覆盖，`ls /etc/sysctl.d/` 看文件名排序 |
| 3 | 防火墙 | `ufw allow 22/tcp && ufw allow 80/tcp && ufw allow 443/tcp && ufw enable` | `ufw status` 三行 `ALLOW`，`Status: active` | 被锁在门外立刻用 VNC 进去 `ufw disable`；注意 **443 是给 xray 的，不是给 HTTPS** |
| 4 | 装 uv | 官方安装脚本，装到 `/root/.local/bin/uv` | `command -v uv` 打印 `/root/.local/bin/uv` | `command not found` → PATH 未生效，直接写绝对路径 |
| 5 | 拉代码 | `git clone -b dev <repo> /opt/ai-chat` | `ls /opt/ai-chat/app/main.py` 存在；`git -C /opt/ai-chat branch --show-current` 输出 `dev` | 目录已存在 → 不要重复 clone，先确认里面是不是旧版本 |
| 6 | 配置 `.env` | `cp /opt/ai-chat/.env.example /opt/ai-chat/.env`，填 `API_KEY`，`chmod 600` | `ls -l /opt/ai-chat/.env` 权限 `-rw-------`；键名齐全 | 启动报 `ValidationError: api_key Field required` → 键没填或拼错；**`.env` 永远不在 git 里，重装必须手工补** |
| 7 | 依赖 | `cd /opt/ai-chat && uv sync` | 无 `Killed`，`.venv/` 生成 | 被 `Killed` → 先 `swapon --show` 确认 swap 真的挂上了 |
| 8 | systemd | 把仓库 `deploy/ai-chat.service` 拷到 `/etc/systemd/system/ai-chat.service`，`systemctl daemon-reload && systemctl enable --now ai-chat` | `systemctl status ai-chat` 同时出现 `active (running)` 与 `enabled`；`ss -lntup \| grep 8000` 是 `127.0.0.1` | `status=203/EXEC` 且无 Python traceback → `ExecStart` 路径错（必须是绝对路径）；有 traceback → 是代码或 `.env` 问题 |
| 9 | Nginx | `apt install nginx`；把 `deploy/nginx-ai-chat.conf` 装到 `sites-available/ai-chat` 并软链到 `sites-enabled`；删 `sites-enabled/default`；`nginx -t && systemctl reload nginx` | `nginx -t` 打印 `test is successful`；`curl -I http://127.0.0.1/` 得 `200`；`curl -sN ... /api/chat/stream` 有 `data:` 帧 | `Content-Length: 612` 这类旧响应 → **删了配置没 reload**，`systemctl reload nginx` 再来；`404` 全被兜成 `200 text/html` → 查 `try_files` 与 `root` 指向 |
| 10 | 前端 + 验证 | 本机 `npm run build` → `scp -r dist /tmp/` → 先清空 `/var/www/ai-chat` 再 `cp -r /tmp/dist/* /var/www/ai-chat/` → `chmod 755` | 公网 `http://<IP>/` 能打开并对话；`console` 无报错 | 403/500 → 目录权限不是 755（700 会继承给子目录）；JS 报 `Expected JavaScript module but got text/html` → 目标文件根本不在磁盘上 |

## 两条铁律（写死，别临场想）

1. **443 被自建 xray 占用**（`*:443 xray pid=804`，仅 TCP）。上 HTTPS 前必须先决定**谁让位**：xray 换端口，或网站换端口。别按"443 空着"的假设直接配证书。
2. **SSH 只认 key**（`/etc/ssh/sshd_config.d/99-hardening.conf`）。新机器顺序**不能反**：
   `写 /root/.ssh/authorized_keys` → **新开一个会话验证 key 能登** → 再关 `PasswordAuthentication` → `sshd -t` → `reload` → **再新开会话复验**。
   顺序反了且 key 又没配对 → 只能走控制台 VNC 回滚，**回滚动作是删 drop-in 文件**，不是把 `PasswordAuthentication` 改回 `yes`（主文件里还有一条 `yes`，谁先命中谁生效，容易反复）。

## 附注（本周实测，写给未来的自己）
- 公网扫描是常态：`access.log` 里会出现 `PRI * HTTP/2.0` 400、`/Bin/ScreenConnect.*.msi` 这类探测；被 `try_files` 兜成 206/200，**返回的是自家首页，不是漏洞**。
- 白天 RTT 168ms、晚高峰 201ms（丢包 10%/20%），属时段性波动，不是服务器问题。