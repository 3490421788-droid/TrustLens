from __future__ import annotations

import asyncio
import hashlib
import json
import os
import subprocess
from pathlib import Path

import pytest
from httpx import AsyncClient

from src.schemas import Case


@pytest.mark.asyncio
async def test_dataset_only_serves_declared_hash_bound_inputs(
    client: AsyncClient, data_root: Path, valid_case: Case
) -> None:
    payload = valid_case.model_dump(mode="json")
    image = b"synthetic image bytes"
    payload["post"]["images"] = [
        {
            "image_id": "img_01",
            "path": "post/image.png",
            "role": "source",
            "sha256": hashlib.sha256(image).hexdigest(),
        }
    ]
    case_root = data_root / valid_case.case_id
    (case_root / "post").mkdir(parents=True)
    (case_root / "case.json").write_text(json.dumps(payload), encoding="utf-8")
    (case_root / "post/image.png").write_bytes(image)
    for relative in [
        ".upload-probe/payload/private.txt",
        ".trustlens-upload-claims/probe.json",
        f"{valid_case.case_id}/.trustlens-upload-claim.json",
        f"{valid_case.case_id}/post/unregistered.txt",
        f"{valid_case.case_id}/upload_manifest.json",
    ]:
        target = data_root / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("SYNTHETIC_PRIVATE_SENTINEL", encoding="utf-8")
        assert (await client.get("/dataset/" + relative)).status_code == 404
    url = f"/dataset/{valid_case.case_id}/post/image.png"
    assert (await client.get(url)).content == image
    head = await client.head(url)
    assert head.status_code == 200 and head.content == b""
    assert head.headers["content-length"] == str(len(image))
    assert (
        await client.get(f"/dataset/{valid_case.case_id}/case.json")
    ).json() == payload
    (case_root / "post/image.png").write_bytes(b"tampered")
    assert (await client.get(url)).status_code == 404
    payload["case_id"] = "other_case"
    (case_root / "case.json").write_text(json.dumps(payload), encoding="utf-8")
    assert (
        await client.get(f"/dataset/{valid_case.case_id}/case.json")
    ).status_code == 404


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "relative",
    [
        "%2eupload-probe/payload/private.txt",
        "%2etrustlens-upload-claims/probe.json",
        "case_demo/%2e%2e/%2eupload-probe/payload/private.txt",
        "case_demo/%2e%2e%5c%2eupload-probe%5cpayload%5cprivate.txt",
        "case_demo/%252e%252e/%252eupload-probe/payload/private.txt",
        "case_demo/post/image.png%3Asecret",
    ],
)
async def test_encoded_internal_paths_are_denied(
    client: AsyncClient, data_root: Path, relative: str
) -> None:
    target = data_root / ".upload-probe/payload/private.txt"
    target.parent.mkdir(parents=True)
    target.write_text("SYNTHETIC_PRIVATE_SENTINEL", encoding="utf-8")
    assert (await client.get("/dataset/" + relative)).status_code == 404


@pytest.mark.asyncio
async def test_declared_image_cannot_follow_directory_link(
    client: AsyncClient, data_root: Path, valid_case: Case, tmp_path: Path
) -> None:
    payload = valid_case.model_dump(mode="json")
    content = b"SYNTHETIC_LINK_SENTINEL"
    payload["post"]["images"] = [
        {
            "image_id": "img_01",
            "path": "post/image.png",
            "role": "source",
            "sha256": hashlib.sha256(content).hexdigest(),
        }
    ]
    case_root = data_root / valid_case.case_id
    case_root.mkdir(parents=True)
    (case_root / "case.json").write_text(json.dumps(payload), encoding="utf-8")
    target = tmp_path / "synthetic_link_target"
    target.mkdir()
    (target / "image.png").write_bytes(content)
    link = case_root / "post"
    junction = False
    try:
        link.symlink_to(target, target_is_directory=True)
    except OSError:
        if os.name != "nt":
            pytest.skip("Host cannot create a directory symlink")
        result = await asyncio.to_thread(
            subprocess.run,
            ["cmd.exe", "/d", "/c", "mklink", "/J", str(link), str(target)],
            capture_output=True,
            check=False,
        )
        if result.returncode:
            pytest.skip("Host cannot create a directory symlink or junction")
        junction = True
    try:
        assert (
            await client.get(f"/dataset/{valid_case.case_id}/post/image.png")
        ).status_code == 404
    finally:
        if junction:
            os.rmdir(link)
        else:
            link.unlink()
