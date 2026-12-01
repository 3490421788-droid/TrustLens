"""Reassemble verified binary parts without overwriting existing files. Python 3.11+."""
import argparse
import hashlib
import json
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--parts-root", required=True)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--output")
    mode.add_argument("--verify-only", action="store_true")
    args = parser.parse_args()
    spec = json.loads(Path(args.manifest).read_text(encoding="utf-8"))
    root = Path(args.parts_root).resolve(strict=True)
    total_hash = hashlib.sha256()
    total_bytes = 0
    names = []
    for part in spec["parts"]:
        name = part["file_name"]
        if type(name) is not str or Path(name).name != name or "/" in name or "\\" in name or name in names:
            raise ValueError("invalid or duplicate part name")
        names.append(name)
        source = root / name
        if source.resolve(strict=True).parent != root or not source.is_file():
            raise ValueError("part must be a regular file inside the specified root")
        if source.stat().st_size != part["bytes"]:
            raise ValueError("part size mismatch")
    output = Path(args.output).open("xb") if args.output else None
    try:
        for part in spec["parts"]:
            digest = hashlib.sha256()
            observed = 0
            with (root / part["file_name"]).open("rb") as stream:
                while block := stream.read(8 * 1024 * 1024):
                    digest.update(block)
                    total_hash.update(block)
                    observed += len(block)
                    total_bytes += len(block)
                    if output:
                        output.write(block)
            if observed != part["bytes"] or digest.hexdigest() != part["sha256"]:
                raise ValueError("part bytes/hash mismatch; any partial output is retained")
        if total_bytes != spec["bytes"] or total_hash.hexdigest() != spec["sha256"]:
            raise ValueError("complete archive bytes/hash mismatch")
    finally:
        if output:
            output.close()
    print(json.dumps({"verified": True, "bytes": total_bytes, "sha256": total_hash.hexdigest(), "parts": len(spec["parts"]), "wrote_output": bool(args.output)}))


if __name__ == "__main__":
    main()
