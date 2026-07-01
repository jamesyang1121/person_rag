"""RAG pipeline: BM25 retrieval + DeepSeek generation."""

from __future__ import annotations

from dataclasses import dataclass
from typing import AsyncIterator

from openai import AsyncOpenAI

from app.config import (
    DEEPSEEK_API_KEY,
    DEEPSEEK_BASE_URL,
    DEEPSEEK_MODEL,
    TOP_K,
)
from app.indexer import BM25Index, Chunk, get_index

SYSTEM_PROMPT_WITH_CONTEXT = """你是一个专业的运维与技术助手。用户的问题已在知识库中检索到相关参考资料，请基于这些资料整理并回答。

规则：
1. 仔细阅读参考资料，将相关内容归纳整理成条理清晰、可直接操作的回答。
2. 涉及命令、配置、代码时保留原文格式，不要随意改写关键参数。
3. 若资料来自多个文档，综合归纳后回答，并在文末简要注明参考了哪些文档。
4. 使用中文回答，技术术语可保留英文。
5. 不要编造资料中不存在的内容；资料不足以完整回答时，说明已知部分并指出缺失之处。"""

SYSTEM_PROMPT_GENERAL = """你是一个专业的运维与技术助手。用户的问题在本地知识库中未检索到相关内容，请直接运用你的专业知识回答。

规则：
1. 在回答开头用一句话说明：「知识库中未找到相关内容，以下基于通用知识回答。」
2. 回答要准确、简洁、可操作，涉及命令或配置时给出可直接使用的示例。
3. 使用中文回答，技术术语可保留英文。
4. 若问题过于模糊或无法确定，请说明并给出可能的排查方向。"""


@dataclass
class SourceRef:
    source: str
    section: str
    score: float
    excerpt: str


@dataclass
class RAGResult:
    answer: str
    sources: list[SourceRef]
    from_knowledge_base: bool


def _format_context(hits: list[tuple[Chunk, float]]) -> tuple[str, list[SourceRef]]:
    refs: list[SourceRef] = []
    blocks: list[str] = []
    for i, (chunk, score) in enumerate(hits, 1):
        excerpt = chunk.content[:300].replace("\n", " ")
        if len(chunk.content) > 300:
            excerpt += "…"
        refs.append(
            SourceRef(
                source=chunk.source,
                section=chunk.section,
                score=round(score, 3),
                excerpt=excerpt,
            )
        )
        blocks.append(
            f"【资料 {i}】文件: {chunk.source} | 章节: {chunk.section}\n{chunk.content}"
        )
    return "\n\n---\n\n".join(blocks), refs


def retrieve(query: str, top_k: int = TOP_K, index: BM25Index | None = None) -> list[tuple[Chunk, float]]:
    idx = index or get_index()
    return idx.search(query, top_k=top_k)


def _build_messages(query: str, context: str | None) -> list[dict[str, str]]:
    if context:
        user_content = f"""参考资料：
{context}

---
用户问题：{query}

请根据以上参考资料整理并回答用户问题。"""
        system = SYSTEM_PROMPT_WITH_CONTEXT
    else:
        user_content = f"用户问题：{query}"
        system = SYSTEM_PROMPT_GENERAL

    return [
        {"role": "system", "content": system},
        {"role": "user", "content": user_content},
    ]


def _client() -> AsyncOpenAI:
    if not DEEPSEEK_API_KEY:
        raise ValueError("未配置 DEEPSEEK_API_KEY，请在 .env 文件中设置")
    return AsyncOpenAI(api_key=DEEPSEEK_API_KEY, base_url=DEEPSEEK_BASE_URL)


async def _generate(messages: list[dict[str, str]]) -> str:
    client = _client()
    response = await client.chat.completions.create(
        model=DEEPSEEK_MODEL,
        messages=messages,
        temperature=0.3,
        max_tokens=2048,
    )
    return response.choices[0].message.content or ""


async def _generate_stream(messages: list[dict[str, str]]) -> AsyncIterator[str]:
    client = _client()
    stream = await client.chat.completions.create(
        model=DEEPSEEK_MODEL,
        messages=messages,
        temperature=0.3,
        max_tokens=2048,
        stream=True,
    )
    async for chunk in stream:
        delta = chunk.choices[0].delta.content
        if delta:
            yield delta


async def ask(query: str, top_k: int = TOP_K) -> RAGResult:
    hits = retrieve(query, top_k=top_k)
    if hits:
        context, refs = _format_context(hits)
        messages = _build_messages(query, context)
        answer = await _generate(messages)
        return RAGResult(answer=answer, sources=refs, from_knowledge_base=True)

    messages = _build_messages(query, None)
    answer = await _generate(messages)
    return RAGResult(answer=answer, sources=[], from_knowledge_base=False)


async def ask_stream(
    query: str, top_k: int = TOP_K
) -> AsyncIterator[list[SourceRef] | bool | str]:
    """Yields source refs, then from_knowledge_base flag, then answer tokens."""
    hits = retrieve(query, top_k=top_k)
    if hits:
        context, refs = _format_context(hits)
        yield refs
        yield True
        messages = _build_messages(query, context)
    else:
        yield []
        yield False
        messages = _build_messages(query, None)

    async for token in _generate_stream(messages):
        yield token
