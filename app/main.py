"""Personal RAG API — BM25 + DeepSeek."""

from __future__ import annotations

import json
import logging
import asyncio
from contextlib import asynccontextmanager
from functools import reduce
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app.config import (
    API_LOG_ENABLED,
    DOCS_DIR,
    HOST,
    ICP_BEIAN_NUMBER,
    ICP_BEIAN_URL,
    MCP_ENABLED,
    MCP_MOUNT_PATH,
    PORT,
    SITE_URL,
)
from app.api_log import setup_api_log
from app.db import init_db, ping_db
from app.indexer import get_index
from app.rag import SourceRef, ask, ask_stream
from app.rate_limit import CHAT_LIMITS, REBUILD_LIMITS, setup_rate_limit

logger = logging.getLogger(__name__)

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"


def _apply_limits(*decorators):
    def wrap(func):
        return reduce(lambda f, d: d(f), decorators, func)
    return wrap


@asynccontextmanager
async def lifespan(app: FastAPI):
    if API_LOG_ENABLED:
        try:
            await asyncio.to_thread(init_db)
        except Exception:
            logger.exception("MySQL 初始化失败，API 访问日志将不可用")

    idx = get_index()
    stats = idx.stats()
    if stats["total_chunks"] == 0:
        logger.warning(
            "知识库未就绪: 请将 .md 文档放入 %s 后执行 POST /api/rebuild 或重启服务",
            DOCS_DIR,
        )
    else:
        logger.info(
            "知识库已加载: %d 片段, %d 文档",
            stats["total_chunks"],
            len(stats["sources"]),
        )
    yield


def create_app() -> FastAPI:
    app_lifespan = lifespan
    mcp_asgi = None

    if MCP_ENABLED:
        from fastmcp.utilities.lifespan import combine_lifespans

        from app.mcp_server import mcp

        mcp_asgi = mcp.http_app(path="/")
        app_lifespan = combine_lifespans(lifespan, mcp_asgi.lifespan)

    app = FastAPI(title="个人知识库 RAG", version="1.0.0", lifespan=app_lifespan)
    setup_rate_limit(app)
    setup_api_log(app)

    if mcp_asgi is not None:
        app.mount(MCP_MOUNT_PATH, mcp_asgi)
        logger.info("MCP 服务已挂载: %s", MCP_MOUNT_PATH)

    return app


app = create_app()


class ChatRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=2000)
    top_k: int = Field(default=5, ge=1, le=10)
    stream: bool = False


class SourceResponse(BaseModel):
    source: str
    section: str
    score: float
    excerpt: str


class ChatResponse(BaseModel):
    answer: str
    sources: list[SourceResponse]
    from_knowledge_base: bool


def _source_to_dict(s: SourceRef) -> dict:
    return {
        "source": s.source,
        "section": s.section,
        "score": s.score,
        "excerpt": s.excerpt,
    }


@app.get("/")
async def index_page(request: Request):
    return _render_index_html(request)


def _seo_base_url(request: Request) -> str:
    return SITE_URL or str(request.base_url).rstrip("/")


def _render_index_html(request: Request) -> Response:
    content = (STATIC_DIR / "index.html").read_text(encoding="utf-8")
    base = _seo_base_url(request)
    content = content.replace("{{SITE_URL}}", base)
    if ICP_BEIAN_NUMBER:
        footer = (
            f'<a href="{ICP_BEIAN_URL}" target="_blank" rel="noopener noreferrer">'
            f"{ICP_BEIAN_NUMBER}</a>"
        )
    else:
        footer = ""
    content = content.replace("{{ICP_FOOTER}}", footer)
    return Response(content=content, media_type="text/html; charset=utf-8")


def _render_seo_file(filename: str, request: Request, media_type: str) -> Response:
    content = (STATIC_DIR / filename).read_text(encoding="utf-8")
    content = content.replace("{{BASE_URL}}", _seo_base_url(request))
    return Response(content=content, media_type=f"{media_type}; charset=utf-8")


@app.get("/robots.txt", include_in_schema=False)
async def robots_txt(request: Request):
    return _render_seo_file("robots.txt", request, "text/plain")


@app.get("/sitemap.xml", include_in_schema=False)
async def sitemap_xml(request: Request):
    return _render_seo_file("sitemap.xml", request, "application/xml")


@app.get("/api/health")
async def health():
    idx = get_index()
    md_count = len(list(DOCS_DIR.glob("*.md"))) if DOCS_DIR.is_dir() else 0
    payload = {
        "status": "ok" if idx.stats()["total_chunks"] else "empty",
        "docs_dir": str(DOCS_DIR),
        "md_files_on_disk": md_count,
        **idx.stats(),
    }
    if API_LOG_ENABLED:
        try:
            payload["api_log_db"] = await asyncio.to_thread(ping_db)
        except Exception as exc:
            payload["api_log_db"] = {"ok": False, "error": str(exc)}
    return payload


@app.post("/api/rebuild")
@_apply_limits(*REBUILD_LIMITS)
async def rebuild_index(request: Request):
    idx = get_index(rebuild=True)
    return {"message": "索引已重建", **idx.stats()}


@app.post("/api/chat", response_model=ChatResponse)
@_apply_limits(*CHAT_LIMITS)
async def chat(request: Request, req: ChatRequest):
    try:
        result = await ask(req.question, top_k=req.top_k)
    except ValueError as e:
        raise HTTPException(status_code=500, detail=str(e)) from e

    return ChatResponse(
        answer=result.answer,
        sources=[SourceResponse(**_source_to_dict(s)) for s in result.sources],
        from_knowledge_base=result.from_knowledge_base,
    )


@app.post("/api/chat/stream")
@_apply_limits(*CHAT_LIMITS)
async def chat_stream(request: Request, req: ChatRequest):
    async def event_generator():
        try:
            async for item in ask_stream(req.question, top_k=req.top_k):
                if isinstance(item, list):
                    payload = {"type": "sources", "data": [_source_to_dict(s) for s in item]}
                elif isinstance(item, bool):
                    payload = {"type": "meta", "data": {"from_knowledge_base": item}}
                else:
                    payload = {"type": "token", "data": item}
                yield f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"
            yield "data: {\"type\": \"done\"}\n\n"
        except ValueError as e:
            err = {"type": "error", "data": str(e)}
            yield f"data: {json.dumps(err, ensure_ascii=False)}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


def main():
    import uvicorn

    uvicorn.run("app.main:app", host=HOST, port=PORT, reload=True)


if __name__ == "__main__":
    main()
