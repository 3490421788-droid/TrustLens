"""Acquire reproducible KB source bytes and enforce the frozen hashes."""

import argparse
import json
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from src.kb.builder import sha256_file
from src.kb.contracts import KBSource

RAW_URLS = {
    "cn-cos-reg-2020-727": "https://www.gov.cn/zhengce/content/2020-06/29/content_5522593.htm",
    "cn-cos-prod-2021-46": "https://www.gov.cn/zhengce/2021-08/06/content_5723520.htm",
    "cn-cos-registration-2021-35": "https://www.gov.cn/zhengce/zhengceku/2021-03/07/content_5591164.htm",
    "cn-cos-net-2023-36": "https://www.gov.cn/zhengce/zhengceku/2023-04/04/5750049/files/264335d52c574473bf03c816c061b136.docx",
    "cn-cos-inspection-2024-52": "https://www.gov.cn/zhengce/zhengceku/202404/P020241031765431594365.docx",
    "cn-cos-risk-2025-37": "https://www.gov.cn/zhengce/zhengceku/202504/P020250410582122785578.doc",
    "cn-cos-reg-docs-2021-32": "https://yjj.sh.gov.cn/cmsres/96/964c7bb0ad2e4f1c918d7f8b112db5c6/418a1f3c029bc6608a45c26d92e02c54.doc",
    "cn-cos-class-2021-51": "https://amr.hainan.gov.cn/himpa/yprz/jchc/hzpbash/202112/P020211229286655174301.doc",
    "cn-cos-efficacy-2021-50": "https://www.nmpa.gov.cn/directory/web/nmpa/images/1617955392218067827.doc",
}


def download(url: str, target: Path) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            target.write_bytes(response.read())
    except (OSError, urllib.error.URLError):
        subprocess.run(
            [
                "curl.exe",
                "-L",
                "--fail",
                "--silent",
                "--show-error",
                "-A",
                "Mozilla/5.0",
                url,
                "-o",
                str(target),
            ],
            check=True,
        )


def ensure_asset(
    target: Path, url: str | None, expected_hash: str, expected_size: int, label: str
) -> None:
    if (
        target.is_file()
        and target.stat().st_size == expected_size
        and sha256_file(target) == expected_hash
    ):
        print(f"verified={label} path={target}")
        return
    if url is None:
        raise ValueError(f"MANUAL_SOURCE_REQUIRED: {target}")
    download(url, target)
    if target.stat().st_size != expected_size or sha256_file(target) != expected_hash:
        raise ValueError(f"DOWNLOADED_SOURCE_MISMATCH: {target}")
    print(f"downloaded={label} path={target}")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--kb-root", type=Path, default=Path("data/kb"))
    args = parser.parse_args()
    sources = [
        KBSource.model_validate(json.loads(line))
        for line in (args.kb_root / "source_catalog.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()
        if line.strip()
    ]
    for source in sources:
        raw_url = RAW_URLS.get(source.document_id)
        ensure_asset(
            args.kb_root / source.raw_path,
            raw_url,
            source.raw_sha256,
            source.raw_size_bytes,
            f"raw:{source.document_id}",
        )
        if source.source_page_path is not None:
            ensure_asset(
                args.kb_root / source.source_page_path,
                source.source_url,
                source.source_page_sha256 or "",
                source.source_page_size_bytes or 0,
                f"page:{source.document_id}",
            )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
