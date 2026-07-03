"""MCP server — expose person_rag knowledge base to MCP clients."""

from __future__ import annotations

import json
from pathlib import Path

from fastmcp import FastMCP

from app.config import DOCS_DIR, SITE_URL
from app.indexer import get_index
from app.rag import ask, retrieve

mcp = FastMCP(
    "person-rag",
    instructions=(
        "运维技术知识库 RAG（BM25 + DeepSeek）。"
        "可用 search_knowledge 检索文档片段，ask_knowledge 生成完整回答，"
        "list_documents 查看文档列表，rebuild_index 重建索引。"
    ),
)


def _json(data: object) -> str:
    return json.dumps(data, ensure_ascii=False, indent=2)


@mcp.tool
def search_knowledge(query: str, top_k: int = 5) -> str:
    """在知识库中检索与问题相关的文档片段（BM25 关键词检索）。

    Args:
        query: 检索关键词或问题
        top_k: 返回片段数量，1-10
    """
    top_k = max(1, min(top_k, 10))
    hits = retrieve(query, top_k=top_k)
    results = [
        {
            "source": chunk.source,
            "section": chunk.section,
            "score": round(score, 3),
            "content": chunk.content,
        }
        for chunk, score in hits
    ]
    return _json({"query": query, "count": len(results), "results": results})


@mcp.tool
async def ask_knowledge(question: str, top_k: int = 5) -> str:
    """基于知识库检索并生成回答（RAG 问答）。

    Args:
        question: 用户问题
        top_k: 检索片段数量，1-10
    """
    top_k = max(1, min(top_k, 10))
    result = await ask(question, top_k=top_k)
    return _json(
        {
            "question": question,
            "answer": result.answer,
            "from_knowledge_base": result.from_knowledge_base,
            "sources": [
                {
                    "source": s.source,
                    "section": s.section,
                    "score": s.score,
                    "excerpt": s.excerpt,
                }
                for s in result.sources
            ],
        }
    )


@mcp.tool
def list_documents() -> str:
    """列出知识库中所有 Markdown 文档及索引片段统计。"""
    idx = get_index()
    stats = idx.stats()
    md_files = sorted(p.name for p in DOCS_DIR.glob("*.md")) if DOCS_DIR.is_dir() else []
    return _json(
        {
            "docs_dir": str(DOCS_DIR),
            "total_chunks": stats["total_chunks"],
            "documents_on_disk": md_files,
            "indexed_sources": stats["sources"],
        }
    )


@mcp.tool
def rebuild_index() -> str:
    """重新扫描 docs 目录并重建 BM25 索引。"""
    idx = get_index(rebuild=True)
    return _json({"message": "索引已重建", **idx.stats()})


@mcp.tool
def knowledge_health() -> str:
    """返回知识库索引与服务状态。"""
    idx = get_index()
    stats = idx.stats()
    md_count = len(list(DOCS_DIR.glob("*.md"))) if DOCS_DIR.is_dir() else 0
    return _json(
        {
            "status": "ok" if stats["total_chunks"] else "empty",
            "site_url": SITE_URL or None,
            "docs_dir": str(DOCS_DIR),
            "md_files_on_disk": md_count,
            **stats,
        }
    )


@mcp.resource("knowledge://docs/{filename}")
def read_document(filename: str) -> str:
    """读取知识库中的 Markdown 文档原文。"""
    safe_name = Path(filename).name
    if safe_name != filename or not safe_name.endswith(".md"):
        raise ValueError("仅支持读取 docs 目录下的 .md 文件")

    doc_path = DOCS_DIR / safe_name
    if not doc_path.is_file():
        raise FileNotFoundError(f"文档不存在: {safe_name}")

    return doc_path.read_text(encoding="utf-8")


def main() -> None:
    """Run MCP server over stdio (for Cursor / Claude Desktop local config)."""
    mcp.run()


if __name__ == "__main__":
    main()
