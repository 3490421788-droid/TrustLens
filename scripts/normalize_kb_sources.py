"""Normalize locally frozen government HTML and Word files to Markdown."""

import argparse
import json
import re
import subprocess
import sys
from html.parser import HTMLParser
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from src.kb.builder import sha256_file
from src.kb.contracts import KBSource


def verify_raw_inputs(kb_root: Path) -> None:
    sources = [
        KBSource.model_validate(json.loads(line))
        for line in (kb_root / "source_catalog.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()
        if line.strip()
    ]
    for source in sources:
        raw_path = kb_root / source.raw_path
        if not raw_path.is_file():
            raise ValueError(f"RAW_SOURCE_MISSING: {raw_path}")
        if raw_path.stat().st_size != source.raw_size_bytes:
            raise ValueError(f"RAW_SOURCE_SIZE_MISMATCH: {raw_path}")
        if sha256_file(raw_path) != source.raw_sha256:
            raise ValueError(f"RAW_SOURCE_HASH_MISMATCH: {raw_path}")


class GovernmentContentParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.depth = 0
        self.active = False
        self.used_fallback = False
        self.parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = dict(attrs)
        classes = set((attributes.get("class") or "").split())
        is_target = attributes.get("id") == "UCAP-CONTENT"
        is_fallback = (
            "pages_content" in classes and not self.parts and not self.used_fallback
        )
        if not self.active and (is_target or is_fallback):
            self.active = True
            self.used_fallback = not is_target
            self.depth = 1
            return
        if self.active:
            self.depth += 1
            if tag in {"p", "div", "li", "tr", "h1", "h2", "h3", "br"}:
                self.parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if not self.active:
            return
        if tag in {"p", "div", "li", "tr", "h1", "h2", "h3"}:
            self.parts.append("\n")
        self.depth -= 1
        if self.depth == 0:
            self.active = False

    def handle_data(self, data: str) -> None:
        if self.active:
            self.parts.append(data)

    def text(self) -> str:
        value = "".join(self.parts).replace("\xa0", " ")
        lines = [re.sub(r"[ \t]+", " ", line).strip() for line in value.splitlines()]
        return "\n\n".join(line for line in lines if line)


def normalize_html(source: Path, output: Path, title: str) -> None:
    parser = GovernmentContentParser()
    parser.feed(source.read_text(encoding="utf-8"))
    body = parser.text()
    if len(body) < 200:
        raise ValueError(f"HTML_CONTENT_NOT_FOUND: {source}")
    output.write_text(f"# {title}\n\n{body}\n", encoding="utf-8", newline="\n")


def normalize_word(source: Path, output: Path, title: str, helper: Path) -> None:
    temporary = output.with_suffix(".txt")
    subprocess.run(
        [
            "powershell",
            "-NoProfile",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(helper),
            "-InputPath",
            str(source),
            "-OutputPath",
            str(temporary),
        ],
        check=True,
    )
    text = temporary.read_text(encoding="utf-8").strip()
    temporary.unlink()
    if len(text) < 200:
        raise ValueError(f"WORD_CONTENT_NOT_FOUND: {source}")
    paragraphs = [line.strip() for line in text.splitlines() if line.strip()]
    output.write_text(
        f"# {title}\n\n" + "\n\n".join(paragraphs) + "\n",
        encoding="utf-8",
        newline="\n",
    )


SOURCES = (
    (
        "cn-cos-reg-2020-727",
        "化妆品监督管理条例",
        "government_pages/cn-cos-reg-2020-727.html",
    ),
    (
        "cn-cos-prod-2021-46",
        "化妆品生产经营监督管理办法",
        "government_pages/cn-cos-prod-2021-46.html",
    ),
    (
        "cn-cos-registration-2021-35",
        "关于实施《化妆品注册备案资料管理规定》有关事项的公告",
        "government_pages/cn-cos-registration-2021-35.html",
    ),
    (
        "cn-cos-net-2023-36",
        "化妆品网络经营监督管理办法",
        "official_files/cn-cos-net-2023-36.docx",
    ),
    (
        "cn-cos-inspection-2024-52",
        "化妆品检查管理办法",
        "official_files/cn-cos-inspection-2024-52.docx",
    ),
    (
        "cn-cos-risk-2025-37",
        "化妆品安全风险监测与评价管理办法",
        "official_files/cn-cos-risk-2025-37.doc",
    ),
    (
        "cn-cos-label-2021-77",
        "化妆品标签管理办法",
        "official_files/cn-cos-label-2021-77.docx",
    ),
    (
        "cn-cos-reg-docs-2021-32",
        "化妆品注册备案资料管理规定",
        "official_files/cn-cos-reg-docs-2021-32.doc",
    ),
    (
        "cn-cos-class-2021-51",
        "化妆品分类规则和分类目录",
        "official_files/cn-cos-class-2021-51.doc",
    ),
    (
        "cn-cos-efficacy-2021-50",
        "化妆品功效宣称评价规范",
        "official_files/cn-cos-efficacy-2021-50.doc",
    ),
)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--kb-root", type=Path, default=Path("data/kb"))
    args = parser.parse_args()
    verify_raw_inputs(args.kb_root)
    raw_root = args.kb_root / "raw"
    output_root = args.kb_root / "snapshots"
    output_root.mkdir(parents=True, exist_ok=True)
    helper = Path(__file__).with_name("extract_kb_word.ps1")
    for document_id, title, relative_path in SOURCES:
        source = raw_root / relative_path
        output = output_root / f"{document_id}.md"
        if source.suffix == ".html":
            normalize_html(source, output, title)
        else:
            normalize_word(source, output, title, helper)
        print(f"normalized={document_id} bytes={output.stat().st_size}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
