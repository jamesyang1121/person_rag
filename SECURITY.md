# Security Policy

## 报告漏洞

如发现安全问题，请通过 GitHub Issues 私下说明（勿在 Issue 中公开密钥、Token 或数据库密码）。

## 密钥与配置

- **切勿**将 `.env` 提交到 Git 仓库
- 复制 `.env.example` 为 `.env` 后填入自己的配置
- 若密钥曾在聊天、日志或误提交中暴露，请立即轮换：
  - DeepSeek API Key
  - MySQL 密码
  - `RAG_API_KEYS`（若已启用）

## 部署建议

- 生产环境建议设置 `RAG_API_KEYS` 保护 `/api/chat`、`/api/rebuild`
- 启用 `RATE_LIMIT_ENABLED` 与 Redis 限流存储
- 反向代理（Nginx）需正确转发 `X-Forwarded-For` / `X-Real-IP`
- MySQL 仅允许应用服务器 IP 访问，勿对公网开放 3306

## 日志

`API_LOG_ENABLED=true` 时会将请求/响应写入 MySQL。响应体可能包含用户提问内容，请限制数据库访问权限并定期清理历史日志。
