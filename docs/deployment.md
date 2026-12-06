> ⚠️ 草案，仅留作架构说明；命令与配置以 `docs/deploy-runbook.md` 和 `deploy/` 为准。
用户浏览器
    │
    ▼
Nginx (80/443)
    ├── /          → /var/www/html（Vue 构建产物）
    └── /api/*     → proxy_pass http://127.0.0.1:8000（FastAPI）

    flowchart TD
    %% 定义用户侧
    User([👨‍💻 用户浏览器])
    
    %% 定义云服务器边界
    subgraph Aliyun["☁️ 阿里云轻量服务器 (硅谷) - Linux (Ubuntu)"]
        
        subgraph Frontend_Static["静态资源层"]
            Dist["📦 Vue3 构建产物 (dist)<br/>HTML / CSS / JS"]
        end

        subgraph Nginx_Layer["🛡️ Nginx 反向代理 (监听 80 / 443)"]
            Router{路由分发}
        end

        subgraph Backend_API["🐍 FastAPI 应用层 (运行于 127.0.0.1:8000)"]
            Uvicorn["Uvicorn 服务器"]
            App["FastAPI 业务代码<br/>(ChatService / LLMClient)"]
            Uvicorn --> App
        end
    end

    %% 定义外部服务
    DeepSeek[("🌐 DeepSeek API<br/>(外部网络)")]

    %% 连线与流量走向
    User -- "1. HTTP/HTTPS 请求\n(包含 / 和 /api)" --> Router
    
    Router -- "2A. 请求路径为 / 或静态文件\n(如 /assets/index.js)" --> Dist
    Dist -- "2B. 直接返回 HTML/JS 给浏览器" --> User
    
    Router -- "3A. 请求路径为 /api/*\n(如 /api/chat/stream)" --> Uvicorn
    App -- "3B. 组装 Prompt 发起请求" --> DeepSeek
    DeepSeek -- "3C. 返回 SSE 流式数据块" --> App
    App -- "3D. 封装为 SSE 响应流" --> Router
    Router -- "3E. Nginx 透传流式数据\n(必须关闭缓冲 proxy_buffering off)" --> User

systemd 模板
[Unit]
Description=AI Chat FastAPI
After=network.target

[Service]
User=www-data
WorkingDirectory=/opt/ai-chat
ExecStart=/opt/ai-chat/venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 2
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target

Nginx 的 location /api/ 草案
location /api/ {
    proxy_pass http://127.0.0.1:8000/;
    proxy_buffering off;          # SSE 关键
    proxy_cache off;
    gzip off;
    proxy_read_timeout 300s;
    proxy_send_timeout 300s;
}