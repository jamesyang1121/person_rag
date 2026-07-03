import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent
DOCS_DIR = BASE_DIR / "docs"
INDEX_CACHE = BASE_DIR / ".cache" / "bm25_index.pkl"

DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY", "")
DEEPSEEK_BASE_URL = os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com")
DEEPSEEK_MODEL = os.getenv("DEEPSEEK_MODEL", "deepseek-chat")

TOP_K = int(os.getenv("RAG_TOP_K", "5"))
MAX_CHUNK_CHARS = int(os.getenv("RAG_MAX_CHUNK_CHARS", "1200"))
MIN_SCORE_RATIO = float(os.getenv("RAG_MIN_SCORE_RATIO", "0.15"))
MIN_ABSOLUTE_SCORE = float(os.getenv("RAG_MIN_ABSOLUTE_SCORE", "6.0"))

HOST = os.getenv("HOST", "0.0.0.0")
PORT = int(os.getenv("PORT", "8000"))
# 站点对外 URL（可选），用于 robots.txt / sitemap.xml；留空则按请求自动推断
SITE_URL = os.getenv("SITE_URL", "").rstrip("/")
ICP_BEIAN_NUMBER = os.getenv("ICP_BEIAN_NUMBER", "").strip()
ICP_BEIAN_URL = os.getenv("ICP_BEIAN_URL", "https://beian.miit.gov.cn/").strip()

# MCP 服务
MCP_ENABLED = os.getenv("MCP_ENABLED", "true").lower() in ("1", "true", "yes")
MCP_MOUNT_PATH = os.getenv("MCP_MOUNT_PATH", "/mcp")

# MySQL（接口访问日志）
MYSQL_HOST = os.getenv("MYSQL_HOST", "127.0.0.1")
MYSQL_PORT = int(os.getenv("MYSQL_PORT", "3306"))
MYSQL_DATABASE = os.getenv("MYSQL_DATABASE", "person_rag")
MYSQL_USER = os.getenv("MYSQL_USER", "person_rag")
MYSQL_PASSWORD = os.getenv("MYSQL_PASSWORD", "")
API_LOG_ENABLED = os.getenv("API_LOG_ENABLED", "true").lower() in ("1", "true", "yes")
API_LOG_MAX_BODY_CHARS = int(os.getenv("API_LOG_MAX_BODY_CHARS", "65535"))

# Rate limiting (for external deployment)
RATE_LIMIT_ENABLED = os.getenv("RATE_LIMIT_ENABLED", "true").lower() in ("1", "true", "yes")
RATE_LIMIT_IP = os.getenv("RATE_LIMIT_IP", "60/minute")
RATE_LIMIT_CHAT = os.getenv("RATE_LIMIT_CHAT", "15/minute")
RATE_LIMIT_REBUILD = os.getenv("RATE_LIMIT_REBUILD", "3/hour")
RATE_LIMIT_HEADER_ENABLED = os.getenv("RATE_LIMIT_HEADER_ENABLED", "false").lower() in ("1", "true", "yes")
RATE_LIMIT_HEADER_NAME = os.getenv("RATE_LIMIT_HEADER_NAME", "X-API-Key")
RATE_LIMIT_HEADER = os.getenv("RATE_LIMIT_HEADER", "30/minute")
TRUST_X_FORWARDED_FOR = os.getenv("TRUST_X_FORWARDED_FOR", "true").lower() in ("1", "true", "yes")
# 限流计数存储：redis://127.0.0.1:6379/0 ；留空或 memory:// 则使用进程内存
RATE_LIMIT_STORAGE_URI = os.getenv("RATE_LIMIT_STORAGE_URI", "redis://127.0.0.1:6379/0")

def _parse_csv(value: str) -> set[str]:
    return {item.strip() for item in value.split(",") if item.strip()}

RAG_API_KEYS = _parse_csv(os.getenv("RAG_API_KEYS", ""))
RATE_LIMIT_IP_WHITELIST = _parse_csv(os.getenv("RATE_LIMIT_IP_WHITELIST", ""))
RATE_LIMIT_IP_BLACKLIST = _parse_csv(os.getenv("RATE_LIMIT_IP_BLACKLIST", ""))
