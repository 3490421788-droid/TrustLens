"""Loopback-only, allowlisted face confirmation UI; no third-party resources."""

from __future__ import annotations

import argparse
import hashlib
import json
import mimetypes
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

PAGE = r"""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>人脸素材逐组确认</title>
<style>
:root{font-family:"Microsoft YaHei",sans-serif;color:#183248;background:#edf3f7}*{box-sizing:border-box}body{margin:0}header{background:#163c59;color:white;padding:24px 4vw}h1{font-size:28px;margin:0 0 10px}p{line-height:1.7;max-width:950px}nav{position:sticky;top:0;background:white;padding:12px 4vw;display:flex;gap:10px;align-items:center;flex-wrap:wrap;z-index:2;border-bottom:1px solid #acc3d4}button,input,select,textarea{font:inherit;padding:9px;border:1px solid #91adbf;border-radius:4px}button{background:#e7f2fa;color:#123e60;cursor:pointer}button:focus-visible,input:focus-visible,textarea:focus-visible{outline:3px solid #318aca}main{padding:20px 4vw}.group{background:white;padding:20px;margin-bottom:24px;border-left:5px solid #789caf}.group.risk{border-left-color:#b64040}.group h2{margin:0 0 8px;font-size:21px}.question{color:#982d2d;font-weight:600}.photos{display:flex;flex-wrap:wrap;gap:12px;align-items:flex-start}.photos figure{margin:0;width:min(340px,100%)}.photos img{width:100%;height:320px;object-fit:contain;background:#e6edf2;cursor:zoom-in}.photos figcaption{font-size:13px;padding:6px;line-height:1.5}.fields{display:grid;grid-template-columns:1fr 1fr;gap:14px;margin-top:18px}.fields label{display:flex;flex-direction:column;gap:7px}textarea{min-height:85px}small{color:#536e81}dialog{width:95vw;height:94vh;padding:12px;border:0;background:#e8eef3}dialog::backdrop{background:#142b42cc}#view{height:calc(100% - 55px);overflow:auto}#large{display:block;margin:auto;max-width:100%;object-fit:contain}#large.full{max-width:none}#status{color:#18553d}@media(max-width:700px){.fields{grid-template-columns:1fr}.photos figure{width:100%}h1{font-size:23px}}@media(prefers-reduced-motion:reduce){*{scroll-behavior:auto}}
</style><header><h1>看着图片确认人物与隐私</h1><p>先给同一个人填写相同代号（如“人物A”），旧批和新批都用这套代号。不需要真实姓名。隐私问题请指出具体图片编号和背景位置；无法确认可选撤出。原表其他内容不变。</p></header>
<nav><button id="all">全部人物组</button><button id="risk">只看8个隐私问题组</button><input id="search" aria-label="来源组搜索" placeholder="搜索 source_013 或 gd_face_person_02"><button id="save">保存确认结果到J盘</button><span id="status" role="status"></span></nav><main id="groups"></main>
<dialog id="zoom"><button id="close">关闭大图</button> <button id="full">切换原尺寸 / 适应窗口</button><span id="caption"></span><div id="view"><img id="large" alt="待确认原尺寸图"></div></dialog>
<script>
const groups=__GROUPS__, answers=__ANSWERS__;const root=document.getElementById('groups');let onlyRisk=false;
function field(label,element){const l=document.createElement('label');l.append(document.createTextNode(label),element);return l}
for(const g of groups){const a=answers[g.id]||{};const s=document.createElement('section');s.className='group'+(g.risk?' risk':'');s.dataset.id=g.id;s.dataset.risk=String(g.risk);const h=document.createElement('h2');h.textContent=g.id+' · '+g.batch;s.append(h);if(g.risk){const p=document.createElement('p');p.className='question';p.textContent=g.question;s.append(p)}const photos=document.createElement('div');photos.className='photos';for(const image of g.images){const f=document.createElement('figure');const img=document.createElement('img');img.src=image.url;img.loading='lazy';img.alt=g.id+' 图片'+image.number;const c=document.createElement('figcaption');c.textContent='图片'+image.number+' · '+image.description;img.onclick=()=>{document.getElementById('large').src=image.url;document.getElementById('caption').textContent=g.id+' 图片'+image.number;document.getElementById('zoom').showModal()};f.append(img,c);photos.append(f)}s.append(photos);const fields=document.createElement('div');fields.className='fields';const person=document.createElement('input');person.placeholder='如：人物A；不能确认填未知';person.value=a.person_code||'';const decision=document.createElement('select');for(const [v,t]of [['','待确认'],['unknown','无法确认'],['keep','确认无须隐私整改'],['redact','需要遮挡/裁剪（下方写具体范围）'],['exclude','撤出本期正式范围']]){const o=document.createElement('option');o.value=v;o.textContent=t;decision.append(o)}decision.value=a.privacy_decision||'';const notes=document.createElement('textarea');notes.placeholder='如：图片2右上角旁人需遮挡；不能确认填未知';notes.value=a.notes||'';fields.append(field('同一人物代号（不同组同人填相同代号）',person),field('隐私处理决定',decision),field('具体位置、处理范围或同人关系备注',notes));s.append(fields);const hint=document.createElement('small');hint.textContent='确认只记录用户事实，不批准真假标签或撤销A门禁。';s.append(hint);for(const input of [person,decision,notes])input.oninput=()=>{answers[g.id]={person_code:person.value,privacy_decision:decision.value,notes:notes.value};document.getElementById('status').textContent='有未保存修改'};root.append(s)}
function filter(){const q=document.getElementById('search').value.trim().toLowerCase();for(const s of root.children)s.hidden=(onlyRisk&&s.dataset.risk!=='true')||!s.dataset.id.toLowerCase().includes(q)}document.getElementById('all').onclick=()=>{onlyRisk=false;filter()};document.getElementById('risk').onclick=()=>{onlyRisk=true;filter()};document.getElementById('search').oninput=filter;document.getElementById('close').onclick=()=>document.getElementById('zoom').close();document.getElementById('full').onclick=()=>document.getElementById('large').classList.toggle('full');document.getElementById('save').onclick=async()=>{try{const r=await fetch('/save',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({answers})});const body=await r.json();if(!r.ok)throw Error(body.error);document.getElementById('status').textContent='已保存：'+body.file}catch(e){document.getElementById('status').textContent='保存失败：'+e.message}};
</script></html>"""


def inventory(private: Path) -> tuple[list[dict], dict[str, Path]]:
    groups: dict[str, dict] = {}
    assets: dict[str, Path] = {}
    risk = {
        "source_013",
        "source_017",
        "source_021",
        "source_009",
        "source_020",
        "source_022",
        "source_025",
        "source_026",
    }
    old = json.loads(
        (
            private / "old_face_formal_review_2026-09-13_v1/original_inventory.json"
        ).read_text(encoding="utf-8")
    )
    heif_chains = json.loads(
        (
            private / "heif_decode_remediation_2026-09-13_v1/derivation_chains.json"
        ).read_text(encoding="utf-8")
    )
    heif = {row["input_sha256"]: row for row in heif_chains}

    def add(
        group_id: str, batch: str, path: Path, expected: str, description: str
    ) -> None:
        path = path.resolve()
        if (
            not path.is_relative_to(private.resolve())
            or hashlib.sha256(path.read_bytes()).hexdigest() != expected
        ):
            raise ValueError("PHOTO_PATH_OR_HASH_INVALID")
        group = groups.setdefault(
            group_id,
            {
                "id": group_id,
                "batch": batch,
                "risk": group_id in risk,
                "question": "确认第三方人像/姓名背景：指出图片编号及允许处理范围，或撤出。"
                if group_id in {"source_013", "source_017", "source_021"}
                else "按原尺寸查看背景/旁人和敏感信息；确认、指出整改位置或撤出。",
                "images": [],
            },
        )
        url = f"/image/{len(assets):03d}"
        assets[url] = path
        group["images"].append(
            {"url": url, "number": len(group["images"]) + 1, "description": description}
        )

    for row in old:
        path = private / "b_data_60" / row["original_path"]
        expected = row["sha256"]
        description = "历史原件，含备用图；点击看大图"
        if path.suffix.lower() in {".heic", ".heif"}:
            chain = heif[expected]
            path = (
                private / "heif_decode_remediation_2026-09-13_v1" / chain["output_path"]
            )
            expected = chain["output_sha256"]
            description = "原HEIC的全尺寸RGB派生，未裁剪"
        add(row["group_id"], "旧批", path, expected, description)
    new_root = private / "first_batch_face_formal_review_2026-09-13_v1"
    seen: set[str] = set()
    for row in json.loads(
        (new_root / "admission_index.json").read_text(encoding="utf-8")
    ):
        case_path = new_root / "cases" / row["sample_id"] / "case.json"
        case = json.loads(case_path.read_text(encoding="utf-8"))
        for image in case["post"]["images"]:
            if image["sha256"] in seen:
                continue
            seen.add(image["sha256"])
            add(
                row["group_id"],
                "新批",
                case_path.parent / image["path"],
                image["sha256"],
                "原照片全尺寸PNG派生，未裁剪",
            )
    return sorted(
        groups.values(),
        key=lambda group: (not group["risk"], group["batch"], group["id"]),
    ), assets


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--port", type=int, default=8793)
    args = parser.parse_args()
    private = args.private_root.resolve()
    output = args.output.resolve()
    if not output.is_relative_to(private):
        raise ValueError("OUTPUT_MUST_BE_PRIVATE")
    output.mkdir(parents=True, exist_ok=True)
    groups, assets = inventory(private)
    known = {group["id"] for group in groups}
    previous = sorted(output.glob("answers_*.json"))
    answers = (
        json.loads(previous[-1].read_text(encoding="utf-8"))["answers"]
        if previous
        else {}
    )
    page = (
        PAGE.replace(
            "__GROUPS__", json.dumps(groups, ensure_ascii=False).replace("<", "\\u003c")
        )
        .replace(
            "__ANSWERS__",
            json.dumps(answers, ensure_ascii=False).replace("<", "\\u003c"),
        )
        .encode()
    )
    (output / "index.html").write_bytes(page)

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            if self.headers.get("Host") not in {
                f"127.0.0.1:{args.port}",
                f"localhost:{args.port}",
            }:
                self.send_error(403)
                return
            route = urlsplit(self.path).path
            if route == "/":
                saved = sorted(output.glob("answers_*.json"))
                latest = (
                    json.loads(saved[-1].read_text(encoding="utf-8"))["answers"]
                    if saved
                    else {}
                )
                data = (
                    PAGE.replace(
                        "__GROUPS__",
                        json.dumps(groups, ensure_ascii=False).replace("<", "\\u003c"),
                    )
                    .replace(
                        "__ANSWERS__",
                        json.dumps(latest, ensure_ascii=False).replace("<", "\\u003c"),
                    )
                    .encode()
                )
                mime = "text/html; charset=utf-8"
            elif route in assets:
                data = assets[route].read_bytes()
                mime = mimetypes.guess_type(str(assets[route]))[0] or "image/png"
            else:
                self.send_error(404)
                return
            self.send_response(200)
            self.send_header("Content-Type", mime)
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_POST(self) -> None:
            origin = self.headers.get("Origin")
            if (
                self.path != "/save"
                or origin != f"http://127.0.0.1:{args.port}"
                or self.headers.get("Host") != f"127.0.0.1:{args.port}"
            ):
                self.send_error(403)
                return
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if not 0 < length < 100000:
                    raise ValueError("保存内容过大")
                body = json.loads(self.rfile.read(length))
                submitted = body["answers"]
                if not isinstance(submitted, dict) or set(submitted) - known:
                    raise ValueError("来源组不匹配")
                for value in submitted.values():
                    if (
                        not isinstance(value, dict)
                        or set(value) != {"person_code", "privacy_decision", "notes"}
                        or any(
                            not isinstance(v, str) or len(v) > 5000
                            for v in value.values()
                        )
                    ):
                        raise ValueError("填写格式不匹配")
                    if value["privacy_decision"] not in {
                        "",
                        "unknown",
                        "keep",
                        "redact",
                        "exclude",
                    }:
                        raise ValueError("隐私选项不匹配")
                name = f"answers_{time.time_ns()}.json"
                with (output / name).open("x", encoding="utf-8") as stream:
                    json.dump(
                        {
                            "schema_version": "user_face_confirmation_v1",
                            "answers": submitted,
                        },
                        stream,
                        ensure_ascii=False,
                        indent=2,
                    )
                result = {"file": str(output / name)}
            except (ValueError, KeyError, OSError) as error:
                self.send_response(400)
                result = {"error": str(error)}
            else:
                self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.end_headers()
            self.wfile.write(json.dumps(result, ensure_ascii=False).encode())

        def log_message(self, format: str, *args: object) -> None:
            pass

    server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    print(
        json.dumps(
            {
                "url": f"http://127.0.0.1:{args.port}",
                "groups": len(groups),
                "images": len(assets),
                "output": str(output),
            }
        ),
        flush=True,
    )
    server.serve_forever()


if __name__ == "__main__":
    main()
