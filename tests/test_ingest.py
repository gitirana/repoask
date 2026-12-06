from pathlib import Path

from repoask.ingest import ChunkingConfig, chunk_code, chunk_markdown, load_repository


def test_markdown_is_split_by_heading_with_line_numbers():
    text = "# Title\n\nintro\n\n## Setup\n\nrun make\n\n## Usage\n\ncall api"
    chunks = chunk_markdown("README.md", text, ChunkingConfig())
    assert [c.heading for c in chunks] == ["Title", "Setup", "Usage"]
    assert chunks[1].start_line == 5
    assert "run make" in chunks[1].text


def test_headings_inside_code_fences_are_ignored():
    text = "# Real\n\n```bash\n# not a heading\necho hi\n```\n"
    chunks = chunk_markdown("doc.md", text, ChunkingConfig())
    assert len(chunks) == 1
    assert chunks[0].heading == "Real"


def test_code_windows_overlap_and_cover_every_line():
    text = "\n".join(f"line {i}" for i in range(1, 101))
    chunks = chunk_code("big.py", text, ChunkingConfig(max_lines=40, overlap_lines=10))
    assert [(c.start_line, c.end_line) for c in chunks] == [(1, 40), (31, 70), (61, 100)]


def test_load_repository_skips_ignored_directories(tmp_path: Path):
    (tmp_path / "node_modules").mkdir()
    (tmp_path / "node_modules" / "dep.js").write_text("module.exports = 1")
    (tmp_path / "app.py").write_text("print('hi')")
    paths = {c.path for c in load_repository(tmp_path)}
    assert paths == {"app.py"}


def test_citation_format(sample_repo: Path):
    chunk = next(c for c in load_repository(sample_repo) if c.path.endswith("session.py"))
    assert chunk.citation.startswith("src/auth/session.py:1-")
