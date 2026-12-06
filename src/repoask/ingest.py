from __future__ import annotations

import hashlib
import re
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from pathlib import Path

from repoask.models import Chunk

MARKDOWN_EXTENSIONS = {".md", ".mdx", ".markdown"}
CODE_EXTENSIONS = {
    ".py",
    ".ts",
    ".tsx",
    ".js",
    ".jsx",
    ".dart",
    ".go",
    ".java",
    ".kt",
    ".rs",
    ".rb",
    ".php",
    ".cs",
    ".swift",
    ".sql",
    ".sh",
    ".yaml",
    ".yml",
    ".toml",
    ".json",
}
SKIP_DIRS = {
    ".git",
    "node_modules",
    ".venv",
    "venv",
    "__pycache__",
    "dist",
    "build",
    ".next",
    ".dart_tool",
    ".idea",
    ".vscode",
    "coverage",
    ".pytest_cache",
    ".ruff_cache",
}
HEADING = re.compile(r"^(#{1,6})\s+(.*)$")


@dataclass(frozen=True)
class ChunkingConfig:
    max_lines: int = 60
    overlap_lines: int = 10
    max_file_bytes: int = 400_000


def iter_files(root: Path, extensions: Iterable[str] | None = None) -> Iterator[Path]:
    allowed = set(extensions) if extensions else MARKDOWN_EXTENSIONS | CODE_EXTENSIONS
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        if any(part in SKIP_DIRS for part in path.relative_to(root).parts):
            continue
        if path.suffix.lower() in allowed:
            yield path


def chunk_id(path: str, start: int, end: int) -> str:
    return hashlib.sha1(f"{path}:{start}:{end}".encode()).hexdigest()[:12]


def window(lines: list[str], start_offset: int, cfg: ChunkingConfig) -> Iterator[tuple[int, int]]:
    if not lines:
        return
    step = max(1, cfg.max_lines - cfg.overlap_lines)
    total = len(lines)
    begin = 0
    while begin < total:
        end = min(total, begin + cfg.max_lines)
        yield start_offset + begin, start_offset + end
        if end == total:
            break
        begin += step


def chunk_markdown(path: str, text: str, cfg: ChunkingConfig) -> list[Chunk]:
    lines = text.splitlines()
    sections: list[tuple[int, int, str]] = []
    current_start = 0
    current_heading = ""
    in_fence = False
    for index, line in enumerate(lines):
        if line.strip().startswith("```"):
            in_fence = not in_fence
        match = None if in_fence else HEADING.match(line)
        if match and index > current_start:
            sections.append((current_start, index, current_heading))
            current_start = index
        if match:
            current_heading = match.group(2).strip()
    sections.append((current_start, len(lines), current_heading))

    chunks: list[Chunk] = []
    for start, end, heading in sections:
        body = lines[start:end]
        if not "".join(body).strip():
            continue
        for a, b in window(body, start, cfg):
            content = "\n".join(lines[a:b]).strip()
            if content:
                chunks.append(Chunk(chunk_id(path, a + 1, b), path, a + 1, b, content, "markdown", heading))
    return chunks


def chunk_code(path: str, text: str, cfg: ChunkingConfig) -> list[Chunk]:
    lines = text.splitlines()
    chunks: list[Chunk] = []
    for a, b in window(lines, 0, cfg):
        content = "\n".join(lines[a:b])
        if content.strip():
            chunks.append(Chunk(chunk_id(path, a + 1, b), path, a + 1, b, content, "code"))
    return chunks


def chunk_file(root: Path, path: Path, cfg: ChunkingConfig) -> list[Chunk]:
    if path.stat().st_size > cfg.max_file_bytes:
        return []
    try:
        text = path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return []
    relative = path.relative_to(root).as_posix()
    if path.suffix.lower() in MARKDOWN_EXTENSIONS:
        return chunk_markdown(relative, text, cfg)
    return chunk_code(relative, text, cfg)


def load_repository(root: Path, cfg: ChunkingConfig | None = None) -> list[Chunk]:
    cfg = cfg or ChunkingConfig()
    root = root.resolve()
    chunks: list[Chunk] = []
    for path in iter_files(root):
        chunks.extend(chunk_file(root, path, cfg))
    return chunks
