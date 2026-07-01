"""BM25 index over markdown docs — lightweight, no vector DB."""

from __future__ import annotations

import logging
import pickle
import re
from dataclasses import dataclass
from pathlib import Path

import jieba
import jieba.analyse
from rank_bm25 import BM25Okapi

from app.config import DOCS_DIR, INDEX_CACHE, MAX_CHUNK_CHARS, MIN_SCORE_RATIO, MIN_ABSOLUTE_SCORE

logger = logging.getLogger(__name__)


@dataclass
class Chunk:
    id: int
    source: str
    section: str
    content: str
    tokens: list[str]


def _tokenize(text: str) -> list[str]:
    """Chinese + English mixed tokenization for BM25."""
    text = text.lower()
    words = jieba.lcut_for_search(text)
    tokens: list[str] = []
    for w in words:
        w = w.strip()
        if not w or len(w) < 2 and not w.isalnum():
            continue
        tokens.append(w)
    # Boost technical terms that jieba may split poorly
    for term in re.findall(r"[a-zA-Z][\w.-]{1,}", text):
        tokens.append(term.lower())
    return tokens


def _split_long_section(section: str, body: str) -> list[tuple[str, str]]:
    """Split by ### if section exceeds max length."""
    if len(body) <= MAX_CHUNK_CHARS:
        return [(section, body)]

    parts = re.split(r"(?=^### )", body, flags=re.MULTILINE)
    if len(parts) == 1:
        paragraphs = body.split("\n\n")
        chunks: list[tuple[str, str]] = []
        buf: list[str] = []
        buf_len = 0
        for para in paragraphs:
            if buf_len + len(para) > MAX_CHUNK_CHARS and buf:
                chunks.append((section, "\n\n".join(buf)))
                buf, buf_len = [], 0
            buf.append(para)
            buf_len += len(para)
        if buf:
            chunks.append((section, "\n\n".join(buf)))
        return chunks

    result: list[tuple[str, str]] = []
    for part in parts:
        part = part.strip()
        if not part:
            continue
        sub_title = section
        if part.startswith("### "):
            first_line, _, rest = part.partition("\n")
            sub_title = f"{section} / {first_line.removeprefix('### ').strip()}"
            part = rest.strip()
        if len(part) <= MAX_CHUNK_CHARS:
            result.append((sub_title, part))
        else:
            for sub_section, sub_body in _split_long_section(sub_title, part):
                result.append((sub_section, sub_body))
    return result


def load_chunks(docs_dir: Path = DOCS_DIR) -> list[Chunk]:
    chunks: list[Chunk] = []
    chunk_id = 0

    for md_path in sorted(docs_dir.glob("*.md")):
        text = md_path.read_text(encoding="utf-8")
        source = md_path.name

        sections = re.split(r"(?=^## )", text, flags=re.MULTILINE)
        for section_block in sections:
            section_block = section_block.strip()
            if not section_block or section_block.startswith("# ") and "\n" not in section_block[2:]:
                if section_block.startswith("# "):
                    continue

            section_title = "概述"
            body = section_block
            if section_block.startswith("## "):
                first_line, _, rest = section_block.partition("\n")
                section_title = first_line.removeprefix("## ").strip()
                body = rest.strip()

            if not body and section_title == "概述":
                body = section_block.removeprefix("# ").strip()
            if not body:
                continue

            for sec, content in _split_long_section(section_title, body):
                content = content.strip()
                if len(content) < 30:
                    continue
                tokens = _tokenize(f"{sec} {content}")
                chunks.append(
                    Chunk(
                        id=chunk_id,
                        source=source,
                        section=sec,
                        content=content,
                        tokens=tokens,
                    )
                )
                chunk_id += 1

    return chunks


class BM25Index:
    def __init__(self) -> None:
        self.chunks: list[Chunk] = []
        self._bm25: BM25Okapi | None = None

    def build(self, docs_dir: Path = DOCS_DIR) -> None:
        if not docs_dir.is_dir():
            logger.warning("知识库目录不存在: %s", docs_dir)
            self.chunks = []
            self._bm25 = None
            return

        md_files = sorted(docs_dir.glob("*.md"))
        if not md_files:
            logger.warning("知识库目录为空，未找到 .md 文件: %s", docs_dir)
            self.chunks = []
            self._bm25 = None
            return

        self.chunks = load_chunks(docs_dir)
        if not self.chunks:
            logger.warning(
                "已找到 %d 个 .md 文件，但未生成有效片段，请检查文档内容: %s",
                len(md_files),
                docs_dir,
            )
            self._bm25 = None
            return

        corpus = [c.tokens for c in self.chunks]
        self._bm25 = BM25Okapi(corpus)

    def search(self, query: str, top_k: int = 5) -> list[tuple[Chunk, float]]:
        if not self._bm25 or not self.chunks:
            return []
        tokens = _tokenize(query)
        if not tokens:
            return []
        scores = self._bm25.get_scores(tokens)
        ranked = sorted(
            zip(self.chunks, scores),
            key=lambda x: x[1],
            reverse=True,
        )
        if not ranked or ranked[0][1] <= 0:
            return []
        max_score = ranked[0][1]
        if max_score < MIN_ABSOLUTE_SCORE:
            return []
        return [
            (chunk, float(score))
            for chunk, score in ranked[: top_k * 2]
            if score >= max_score * MIN_SCORE_RATIO and score > 0
        ][:top_k]

    def save(self, path: Path = INDEX_CACHE) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("wb") as f:
            pickle.dump({"chunks": self.chunks, "bm25": self._bm25}, f)

    def load(self, path: Path = INDEX_CACHE) -> bool:
        if not path.exists():
            return False
        with path.open("rb") as f:
            data = pickle.load(f)
        self.chunks = data["chunks"]
        self._bm25 = data["bm25"]
        return True

    def stats(self) -> dict:
        sources: dict[str, int] = {}
        for c in self.chunks:
            sources[c.source] = sources.get(c.source, 0) + 1
        return {
            "total_chunks": len(self.chunks),
            "sources": sources,
        }


_index: BM25Index | None = None


def get_index(rebuild: bool = False) -> BM25Index:
    global _index
    if _index is not None and not rebuild:
        return _index

    idx = BM25Index()
    docs_mtime = max((p.stat().st_mtime for p in DOCS_DIR.glob("*.md")), default=0)
    cache_mtime = INDEX_CACHE.stat().st_mtime if INDEX_CACHE.exists() else 0

    if not rebuild and cache_mtime >= docs_mtime and idx.load():
        _index = idx
        return _index

    idx.build()
    idx.save()
    _index = idx
    return _index
