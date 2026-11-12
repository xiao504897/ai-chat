用户浏览器
    │
    ▼
Nginx (80/443)
    ├── /          → /var/www/html（Vue 构建产物）
    └── /api/*     → proxy_pass http://127.0.0.1:8000（FastAPI）