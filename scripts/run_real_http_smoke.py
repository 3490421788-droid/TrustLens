"""Run one Case through the real HTTP API profile and save contract snapshots."""

from __future__ import annotations

import argparse
import asyncio
import json
import re
import sys
from pathlib import Path
from urllib.parse import urlsplit

from httpx import ASGITransport, AsyncClient

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if __package__ in {None, ""} and str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

SENSITIVE_ENV_KEY_PARTS = (
    "ACCESS_KEY",
    "API_KEY",
    "CREDENTIAL",
    "PASSWORD",
    "PRIVATE_KEY",
    "SECRET",
    "TOKEN",
)
ENV_ASSIGNMENT = re.compile(r"^(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*)$")


def existing_file(value: str) -> Path:
    path = Path(value).expanduser().resolve()
    if not path.is_file():
        raise argparse.ArgumentTypeError(f"file does not exist: {path}")
    return path


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", type=existing_file, required=True)
    parser.add_argument(
        "--output",
        type=Path,
        help="snapshot output path; required unless --preflight-only is used",
    )
    parser.add_argument(
        "--env-file",
        type=existing_file,
        help="UTF-8 dotenv file; process environment variables still take precedence",
    )
    parser.add_argument(
        "--preflight-only",
        action="store_true",
        help="validate the Case, runtime profile, and enabled dependency paths, then exit",
    )
    parser.add_argument("--overwrite", action="store_true")
    return parser


def load_settings(env_file: Path | None) -> object:
    from services.api.config import ApiSettings

    return ApiSettings(_env_file=env_file, _env_file_encoding="utf-8")


def validate_env_file_safety(env_file: Path) -> None:
    """Reject credential-bearing demo env entries without echoing their values."""

    findings: list[str] = []
    for line_number, raw_line in enumerate(
        env_file.read_text(encoding="utf-8").splitlines(), start=1
    ):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if "PRIVATE KEY-----" in line.upper():
            findings.append(f"line {line_number}: embedded private key material")
            continue
        match = ENV_ASSIGNMENT.fullmatch(line)
        if match is None:
            continue
        key, raw_value = match.groups()
        value = raw_value.strip().strip("'\"")
        upper_key = key.upper()
        if value and any(part in upper_key for part in SENSITIVE_ENV_KEY_PARTS):
            findings.append(f"line {line_number}: sensitive key {key}")
            continue
        if key == "TRUSTLENS_DATABASE_URL" and value:
            parsed = urlsplit(value)
            if parsed.username is not None or parsed.password is not None:
                findings.append(
                    f"line {line_number}: credentials in TRUSTLENS_DATABASE_URL"
                )
    if findings:
        raise ValueError("DEMO_ENV_SAFETY_FAILED:\n- " + "\n- ".join(findings))


def _preflight(case_path: Path, case: object, settings: object) -> str:
    from services.api.config import ApiSettings
    from src.adapters.ppocr import verify_ocr_model_snapshot
    from src.schemas import Case

    if not isinstance(case, Case) or not isinstance(settings, ApiSettings):
        raise TypeError("preflight requires Case and ApiSettings instances")
    if settings.runtime_profile != "local_fallback":
        raise ValueError("TRUSTLENS_RUNTIME_PROFILE must be local_fallback")

    configured_case = settings.data_root.resolve() / case.case_id / "case.json"
    failures: list[str] = []
    if case_path.resolve() != configured_case:
        failures.append(
            f"case path must equal TRUSTLENS_DATA_ROOT/<case_id>/case.json: {configured_case}"
        )

    paths: list[tuple[str, Path, str]] = [
        ("data root", settings.data_root, "directory"),
        ("OCR Python", settings.ocr_python, "file"),
        ("OCR detection model", settings.ocr_detection_model_dir, "directory"),
        ("OCR recognition model", settings.ocr_recognition_model_dir, "directory"),
        ("MediaPipe Python", settings.mediapipe_python, "file"),
        ("MediaPipe task model", settings.mediapipe_task_model, "file"),
    ]
    if case.comments:
        paths.extend(
            [
                ("review Python", settings.review_python, "file"),
                ("review model", settings.review_model_dir, "directory"),
            ]
        )
    if settings.iml_vit_enabled:
        paths.extend(
            [
                ("IML-ViT Python", settings.iml_vit_python, "file"),
                ("IML-ViT source", settings.iml_vit_source_root, "directory"),
                ("IML-ViT checkpoint", settings.iml_vit_checkpoint, "file"),
            ]
        )
    if settings.rag_enabled:
        paths.extend(
            [
                ("RAG Python", settings.rag_python, "file"),
                ("RAG knowledge base", settings.rag_kb_root, "directory"),
                ("RAG model root", settings.rag_model_root, "directory"),
            ]
        )
    if settings.co_spy_enabled:
        paths.extend(
            [
                ("CO-SPY Python", settings.co_spy_python, "file"),
                ("CO-SPY source", settings.co_spy_source_root, "directory"),
                ("CO-SPY model root", settings.co_spy_model_root, "directory"),
            ]
        )
    if settings.aide_enabled:
        paths.extend(
            [
                ("AIDE Python", settings.aide_python, "file"),
                ("AIDE source", settings.aide_source_root, "directory"),
                ("AIDE checkpoint", settings.aide_checkpoint, "file"),
            ]
        )
    if settings.xmodal_enabled:
        paths.extend(
            [
                ("cross-modal Python", settings.xmodal_python, "file"),
                ("SigLIP model", settings.xmodal_siglip_model, "directory"),
                ("Qwen model", settings.xmodal_qwen_model, "directory"),
            ]
        )
    for label, path, kind in paths:
        exists = path.resolve().is_file() if kind == "file" else path.resolve().is_dir()
        if not exists:
            failures.append(f"{label} {kind} is missing: {path.resolve()}")
    if failures:
        raise ValueError("DEMO_PREFLIGHT_FAILED:\n- " + "\n- ".join(failures))
    ocr_revision = verify_ocr_model_snapshot(
        settings.ocr_detection_model_dir,
        settings.ocr_recognition_model_dir,
    )
    settings.artifact_root.resolve().mkdir(parents=True, exist_ok=True)
    return ocr_revision


async def _request_json(
    client: AsyncClient, method: str, url: str, **kwargs: object
) -> object:
    response = await client.request(method, url, **kwargs)
    if response.is_error:
        raise RuntimeError(
            f"HTTP_SMOKE_FAILED: {method} {url} returned {response.status_code}: "
            f"{response.text[:2000]}"
        )
    return response.json()


async def _ensure_case(client: AsyncClient, case: object) -> None:
    from src.schemas import Case

    validated_case = Case.model_validate(case)
    response = await client.post(
        "/api/cases", json=validated_case.model_dump(mode="json")
    )
    if response.status_code < 400:
        return
    if response.status_code != 409:
        raise RuntimeError(
            "HTTP_SMOKE_FAILED: POST /api/cases returned "
            f"{response.status_code}: {response.text[:2000]}"
        )
    existing = await _request_json(
        client, "GET", f"/api/cases/{validated_case.case_id}"
    )
    if Case.model_validate(existing) != validated_case:
        raise RuntimeError(
            "HTTP_SMOKE_CASE_CONFLICT: existing Case content differs from input"
        )


async def run(case_path: Path, settings: object | None = None) -> dict[str, object]:
    from services.api.app import create_app
    from services.api.config import ApiSettings
    from src.schemas import Case, Evidence, Report, Run

    case = Case.model_validate_json(
        await asyncio.to_thread(case_path.read_text, encoding="utf-8")
    )
    resolved_settings = ApiSettings() if settings is None else settings
    if not isinstance(resolved_settings, ApiSettings):
        raise TypeError("settings must be an ApiSettings instance")
    _preflight(case_path, case, resolved_settings)
    app = create_app(resolved_settings)
    transport = ASGITransport(app=app)
    async with (
        app.router.lifespan_context(app),
        AsyncClient(transport=transport, base_url="http://trustlens.local") as client,
    ):
        await _ensure_case(client, case)
        run_payload = await _request_json(
            client, "POST", f"/api/cases/{case.case_id}/analyze"
        )
        run_snapshot = Run.model_validate(run_payload)
        evidence_payload = await _request_json(
            client, "GET", f"/api/runs/{run_snapshot.run_id}/evidence"
        )
        report_payload = await _request_json(
            client, "GET", f"/api/runs/{run_snapshot.run_id}/report"
        )
    if not isinstance(evidence_payload, list):
        raise TypeError("HTTP_SMOKE_INVALID_EVIDENCE_RESPONSE: expected a JSON array")
    evidence_list = tuple(Evidence.model_validate(item) for item in evidence_payload)
    report = Report.model_validate(report_payload)
    return {
        "schema_version": "int_m2_http_smoke_1.0",
        "case_id": case.case_id,
        "run": run_snapshot.model_dump(mode="json"),
        "evidence": [item.model_dump(mode="json") for item in evidence_list],
        "report": report.model_dump(mode="json"),
    }


async def main_async(argv: list[str] | None = None) -> int:
    from src.adapters.publication import (
        claim_publication,
        finalize_publication,
        rollback_publication,
    )

    parser = build_parser()
    args = parser.parse_args(argv)
    if not args.preflight_only and args.output is None:
        parser.error("--output is required unless --preflight-only is used")
    if args.env_file is not None:
        validate_env_file_safety(args.env_file)
    settings = load_settings(args.env_file)
    if args.preflight_only:
        from src.schemas import Case

        case = Case.model_validate_json(
            await asyncio.to_thread(args.case.read_text, encoding="utf-8")
        )
        ocr_revision = await asyncio.to_thread(_preflight, args.case, case, settings)
        print("DEMO_PREFLIGHT_PASSED")
        print(f"OCR_REVISION={ocr_revision}")
        return 0

    if args.output is None:  # pragma: no cover - argparse exits above
        raise AssertionError("output path is required for a real run")
    output = args.output.resolve()
    claim = await asyncio.to_thread(
        claim_publication, (output,), overwrite=args.overwrite
    )
    try:
        record = await run(args.case, settings)
        payload = (
            json.dumps(record, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
        ).encode("utf-8")
    except Exception:
        await asyncio.to_thread(rollback_publication, claim)
        raise
    await asyncio.to_thread(
        finalize_publication,
        claim,
        file_payloads={output: payload},
        required_directories=(),
    )
    print(output)
    return 0


def main(argv: list[str] | None = None) -> int:
    return asyncio.run(main_async(argv))


if __name__ == "__main__":
    raise SystemExit(main())
