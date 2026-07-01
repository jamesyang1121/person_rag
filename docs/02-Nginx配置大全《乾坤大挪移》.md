# Nginx 配置大全

> 涵盖反向代理、SSL证书、SPA部署、负载均衡、缓存加速、跨域等核心场景。

---

## 一、反向代理通用配置（proxy.conf）

单个配置文件，被各站点 `include` 引用：

```nginx
proxy_redirect off;
proxy_set_header Host $host;
proxy_set_header X-Real-IP $remote_addr;
proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;

client_max_body_size 300m;
client_body_buffer_size 512k;
client_header_buffer_size 64k;
large_client_header_buffers 4 32k;

proxy_connect_timeout 60;
proxy_send_timeout 90;
proxy_read_timeout 90;

proxy_buffer_size 16k;
proxy_buffers 4 64k;
proxy_busy_buffers_size 128k;
proxy_temp_file_write_size 128k;
```

---

## 二、HTTP 强制跳转 HTTPS

```nginx
server {
    listen 80;
    listen 443 ssl;
    server_name example.com;

    # SSL 证书
    ssl_certificate /etc/ssl/1_example.com_bundle.crt;
    ssl_certificate_key /etc/ssl/2_example.com.key;
    ssl_session_timeout 5m;
    ssl_protocols TLSv1.1 TLSv1.2 TLSv1.3;
    ssl_ciphers ECDHE-RSA-AES128-GCM-SHA256:HIGH:!aNULL:!MD5:!RC4:!DHE;
    ssl_prefer_server_ciphers on;

    # 301 跳转（放最后，避免影响 API 代理）
    if ($scheme = http) {
        return 301 https://$server_name$request_uri;
    }
}
```

---

## 三、VUE/React SPA 部署

```nginx
server {
    listen 80;
    server_name example.com;
    root /www/wwwroot/example.com/dist;
    index index.html;

    # SPA 路由支持
    location / {
        try_files $uri $uri/ /index.html;
    }

    # 静态资源缓存
    location ~ .*\.(gif|jpg|jpeg|png|bmp|swf)$ {
        expires 30d;
    }
    location ~ .*\.(js|css)?$ {
        expires 12h;
    }
}
```

---

## 四、反向代理 + 跨域

```nginx
location ^~/api/ {
    proxy_pass http://backend:8080/api/;

    # 请求头
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_set_header X-Forwarded-Host $host;
    proxy_set_header X-Forwarded-Port $server_port;

    # SSL 代理（目标为 HTTPS 时）
    proxy_ssl_name $host;
    proxy_ssl_server_name on;

    # 跨域（后端未配置时开启）
    add_header Access-Control-Allow-Credentials true;
    add_header Access-Control-Allow-Methods *;
    add_header Access-Control-Allow-Headers *;
}
```

---

## 五、反向代理 + CDN 缓存

> **关键：** Nginx 必须开启缓存，腾讯云 CDN 加速才能生效。

```nginx
location ^~/ {
    proxy_pass http://backend:9043;
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_http_version 1.1;

    # 响应头标记缓存状态
    add_header X-Cache $upstream_cache_status;

    # 静态资源缓存规则
    if ($uri ~* "\.(gif|png|jpg|css|js|woff|woff2)$") {
        expires 1m;
    }

    # Nginx 缓存配置
    proxy_ignore_headers Set-Cookie Cache-Control expires;
    proxy_cache cache_one;
    proxy_cache_key $host$uri$is_args$args;
    proxy_cache_valid 200 304 301 302 1m;
}
```

---

## 六、负载均衡（upstream）

### 基础配置
```nginx
http {
    include proxy.conf;

    upstream tomcats {
        server localhost:8887;
        server localhost:8886;
    }

    upstream nginx_video {
        server 172.17.0.9:9005;
        server 172.17.0.2:9005;
        server 172.17.0.8:9005;
        server 172.17.0.10:9005;
    }

    server {
        listen 8885;
        server_name 192.168.10.162;

        location / {
            proxy_pass http://tomcats;
            proxy_set_header Host $host:8885;
            proxy_redirect default;
        }
    }
}
```

### 宝塔面板性能调优
```nginx
events {
    use epoll;
    worker_connections 51200;
    multi_accept on;
}

http {
    server_names_hash_bucket_size 512;
    client_header_buffer_size 32k;
    large_client_header_buffers 4 32k;
    client_max_body_size 50m;

    # FastCGI 优化
    fastcgi_connect_timeout 300;
    fastcgi_send_timeout 300;
    fastcgi_read_timeout 300;
    fastcgi_buffer_size 64k;
    fastcgi_buffers 4 64k;
    fastcgi_busy_buffers_size 128k;
    fastcgi_temp_file_write_size 256k;

    # Gzip 压缩
    gzip on;
    gzip_min_length 1k;
    gzip_buffers 4 16k;
    gzip_comp_level 2;
    gzip_types text/plain application/javascript text/css application/xml;
    gzip_vary on;
    gzip_proxied expired no-cache no-store private auth;
    gzip_disable "MSIE [1-6]\.";

    # 并发连接限制
    limit_conn_zone $binary_remote_addr zone=perip:10m;
    limit_conn_zone $server_name zone=perserver:10m;

    server_tokens off;
}
```

---

## 七、SSL 证书部署流程

1. 申请证书（如 TrustAsia TLS RSA CA 免费一年期）
2. 下载证书，得到两个文件：
   - `1_域名_bundle.crt`（证书）
   - `2_域名.key`（私钥）
3. 上传到服务器 `/etc/ssl/` 目录
4. Nginx 配置：
```nginx
server {
    listen 443 ssl;
    server_name example.com;

    ssl_certificate /etc/ssl/1_example.com_bundle.crt;
    ssl_certificate_key /etc/ssl/2_example.com.key;
    ssl_session_timeout 5m;
    ssl_protocols TLSv1 TLSv1.1 TLSv1.2;
    ssl_ciphers ECDHE-RSA-AES128-GCM-SHA256:HIGH:!aNULL:!MD5:!RC4:!DHE;
    ssl_prefer_server_ciphers on;
}
```
5. 重载 Nginx：`nginx -s reload`

---

## 八、VUE 打包后 API 404 解决

```nginx
# 前端页面刷新 404
location / {
    try_files $uri $uri/ /index.html;
}

# API 代理（解决 VUE 打包后接口报错 404）
location /api {
    proxy_pass https://backend.example.com/api;
}
```

---

## 九、常见问题

### Nginx 403 Forbidden
原因：Nginx 以 `www` 用户运行，站点文件权限不足。
```bash
sudo chown -R www:www /www/wwwroot/example.com/dist/*
nginx -s reload
```

---

## 十、安全加固

```nginx
# 禁止访问敏感文件
location ~ ^/(\.user.ini|\.htaccess|\.git|\.env|\.svn|\.project|LICENSE|README.md) {
    return 404;
}

# 证书验证目录保护
location ~ \.well-known {
    allow all;
}
if ($uri ~ "^/\.well-known/.*\.(php|jsp|py|js|css|lua|ts|go|zip|tar\.gz|rar|7z|sql|bak)$") {
    return 403;
}
```
