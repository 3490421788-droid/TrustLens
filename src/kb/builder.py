"""Build a deterministic JSONL KB snapshot from local source files."""

import hashlib
import json
import re
from pathlib import Path

from .contracts import KBChunk, KBSource


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def derive_chunks(
    source: KBSource, text: str, chunk_chars: int = 800
) -> tuple[KBChunk, ...]:
    """Derive the only valid ordered Chunk set for one frozen source."""
    chunks: list[KBChunk] = []
    index = 1
    spans = [
        (match.start(), match.end())
        for match in re.finditer(r"\S(?:.*?\S)?(?=\n{2,}|\Z)", text, re.DOTALL)
    ]
    grouped: list[tuple[int, int]] = []
    group_start: int | None = None
    group_end: int | None = None
    for start, end in spans:
        if end - start > chunk_chars:
            if group_start is not None and group_end is not None:
                grouped.append((group_start, group_end))
                group_start = None
                group_end = None
            for offset in range(start, end, chunk_chars):
                grouped.append((offset, min(offset + chunk_chars, end)))
            continue
        if group_start is None:
            group_start, group_end = start, end
            continue
        if end - group_start <= chunk_chars:
            group_end = end
        else:
            if group_end is None:
                raise AssertionError("group_end must exist when group_start exists")
            grouped.append((group_start, group_end))
            group_start, group_end = start, end
    if group_start is not None and group_end is not None:
        grouped.append((group_start, group_end))

    for start, end in grouped:
        piece = text[start:end]
        if piece.strip():
            chunks.append(
                KBChunk(
                    document_id=source.document_id,
                    chunk_id=f"{source.document_id}-chunk-{index:03d}",
                    text=piece,
                    section="snapshot",
                    page=None,
                    char_start=start,
                    char_end=start + len(piece),
                    source_sha256=source.source_sha256,
                )
            )
            index += 1
    return tuple(chunks)


def build_snapshot(
    kb_root: Path, chunk_chars: int = 800, *, write_outputs: bool = True
) -> tuple[list[KBSource], list[KBChunk]]:
    """Validate catalog hashes and emit deterministic paragraph-based chunks."""
    catalog_path = kb_root / "source_catalog.jsonl"
    sources: list[KBSource] = []
    chunks: list[KBChunk] = []
    source_ids: set[str] = set()
    for raw_line in catalog_path.read_text(encoding="utf-8").splitlines():
        if not raw_line.strip():
            continue
        source = KBSource.model_validate(json.loads(raw_line))
        if source.document_id in source_ids:
            raise ValueError(f"DUPLICATE_SOURCE_ID: {source.document_id}")
        source_ids.add(source.document_id)
        source_path = kb_root / source.local_path
        actual = sha256_file(source_path)
        if actual != source.source_sha256:
            raise ValueError(f"SOURCE_HASH_MISMATCH: {source.document_id}")
        sources.append(source)
        text = source_path.read_text(encoding="utf-8")
        chunks.extend(derive_chunks(source, text, chunk_chars))
    sources.sort(key=lambda item: item.document_id)
    chunks.sort(key=lambda item: item.chunk_id)
    if write_outputs:
        (kb_root / "sources.jsonl").write_text(
            "".join(item.model_dump_json() + "\n" for item in sources),
            encoding="utf-8",
            newline="\n",
        )
        (kb_root / "chunks.jsonl").write_text(
            "".join(item.model_dump_json() + "\n" for item in chunks),
            encoding="utf-8",
            newline="\n",
        )
    return sources, chunks
