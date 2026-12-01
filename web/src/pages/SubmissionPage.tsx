import { ArrowLeft, ArrowRight, ImagePlus, Upload, X } from "lucide-react";
import { useEffect, useRef, useState, type ChangeEvent, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";

import { analyzeCase, ApiClientError, getCase, getHealth, uploadCase } from "../api/client";
import { describeError } from "../api/errors";
import type { Case } from "../api/types";
import { ModelFoundation } from "../components/ModelFoundation";
import { buildUploadCase, FILE_TYPES, focusLabels, matchesUpload, MAX_COMMENTS, MAX_CONTENT_LENGTH, parseCommentCsv, parsePastedComments, readFile, rememberSubmission, validateImage, type CommentDraft, type ReadingFocus } from "../data/submission";
import "../submission.css";

interface Picture { file: File; url: string | null }
const stages = { idle: "提交并开始核验", preparing: "正在读取并校验材料", uploading: "正在上传材料", analyzing: "材料已上传，正在等待核验结果" } as const;

function messageFor(error: unknown): string {
  if (error instanceof Error && !("code" in error)) return error.message;
  const detail = describeError(error);
  const messages: Record<string, string> = {
    IMAGE_PRIVACY_METADATA_DETECTED: "图片含位置、作者或设备等隐私元数据，服务已拒绝接收。请保留原图，并提供已去除隐私元数据的副本后重试。",
    UPLOAD_LIMIT_EXCEEDED: "材料超过服务的大小或数量限制，请减少本次输入。",
    UPLOAD_IMAGE_INVALID: "图片无法解码或属于不支持的格式，请重新选择 JPG、PNG 或 WebP。",
    UPLOAD_TYPE_MISMATCH: "图片扩展名与实际格式不一致，请使用正确导出的文件。",
    INPUT_HASH_MISMATCH: "图片内容与上传记录不一致，已停止本次提交。请重新选择文件。",
    MODEL_NOT_AVAILABLE: "材料已保存，但核验服务的模型尚未就绪。服务准备好后可重试核验，无需重新上传。",
  };
  return messages[detail.code ?? ""] ?? detail.message;
}

export function SubmissionPage() {
  const navigate = useNavigate();
  const [mode, setMode] = useState<"pair" | "single">("pair");
  const [before, setBefore] = useState<Picture | null>(null);
  const [after, setAfter] = useState<Picture | null>(null);
  const [additional, setAdditional] = useState<Picture[]>([]);
  const [content, setContent] = useState("");
  const [platform, setPlatform] = useState("");
  const [product, setProduct] = useState("");
  const [commentText, setCommentText] = useState("");
  const [csvComments, setCsvComments] = useState<CommentDraft[] | null>(null);
  const [csvName, setCsvName] = useState("");
  const [focus, setFocus] = useState<ReadingFocus>("all");
  const [note, setNote] = useState("");
  const [profile, setProfile] = useState("checking");
  const [healthRetry, setHealthRetry] = useState(0);
  const [stage, setStage] = useState<keyof typeof stages>("idle");
  const [csvReading, setCsvReading] = useState(false);
  const [uploaded, setUploaded] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const receipt = useRef<Case | null>(null);
  const caseId = useRef<string | null>(null);
  const beforeInput = useRef<HTMLInputElement>(null);
  const afterInput = useRef<HTMLInputElement>(null);
  const urls = useRef(new Set<string>());
  const mounted = useRef(true);
  const submitting = useRef(false);

  useEffect(() => {
    mounted.current = true;
    const owned = urls.current;
    return () => { mounted.current = false; for (const url of owned) URL.revokeObjectURL(url); };
  }, []);

  useEffect(() => {
    let disposed = false;
    getHealth().then((health) => { if (!disposed) setProfile(health.profile); }).catch(() => { if (!disposed) setProfile("unavailable"); });
    return () => { disposed = true; };
  }, [healthRetry]);

  function changed() { receipt.current = null; caseId.current = null; setUploaded(false); setError(null); }
  function preview(file: File): Picture {
    const url = typeof URL.createObjectURL === "function" ? URL.createObjectURL(file) : null;
    if (url) urls.current.add(url);
    return { file, url };
  }
  function release(picture: Picture | null) { if (picture?.url) { URL.revokeObjectURL(picture.url); urls.current.delete(picture.url); } }
  function choosePicture(event: ChangeEvent<HTMLInputElement>, role: "before" | "after") {
    const file = event.currentTarget.files?.[0];
    if (!file) return;
    try {
      validateImage(file);
      release(role === "before" ? before : after);
      const value = preview(file);
      if (role === "before") setBefore(value); else setAfter(value);
      changed();
    } catch (caught) { event.currentTarget.value = ""; setError(messageFor(caught)); }
  }
  function removePicture(role: "before" | "after") {
    release(role === "before" ? before : after);
    if (role === "before") { setBefore(null); if (beforeInput.current) beforeInput.current.value = ""; }
    else { setAfter(null); if (afterInput.current) afterInput.current.value = ""; }
    changed();
  }
  function chooseAdditional(event: ChangeEvent<HTMLInputElement>) {
    const files = Array.from(event.currentTarget.files ?? []);
    try {
      if (files.length + additional.length > 4) throw new Error("最多添加 4 张补充图片，本次总计最多 6 张。");
      files.forEach(validateImage);
      setAdditional([...additional, ...files.map(preview)]); changed();
    } catch (caught) { setError(messageFor(caught)); }
    event.currentTarget.value = "";
  }
  async function importComments(event: ChangeEvent<HTMLInputElement>) {
    const file = event.currentTarget.files?.[0];
    event.currentTarget.value = "";
    if (!file) return;
    setCsvReading(true);
    try {
      if (!/\.csv$/i.test(file.name) || file.size > 1024 * 1024) throw new Error("请上传不超过 1 MB 的 UTF-8 CSV 评论文件。");
      const rows = parseCommentCsv(new TextDecoder("utf-8", { fatal: true }).decode(await readFile(file)));
      if (mounted.current) { setCsvComments(rows); setCsvName(file.name); changed(); }
    } catch (caught) { if (mounted.current) setError(caught instanceof TypeError ? "CSV 不是 UTF-8 编码，请重新导出为 UTF-8 CSV。" : messageFor(caught)); }
    finally { if (mounted.current) setCsvReading(false); }
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (submitting.current || csvReading) return;
    setError(null);
    if (!after || (mode === "pair" && !before)) { setError(mode === "single" ? "请选择一张待核验图片。" : "请选择使用前和使用后两张图片。"); (mode === "single" || before ? afterInput : beforeInput).current?.focus(); return; }
    if (!content.trim()) { setError("请填写要核验的帖子原文或功效宣称。"); document.getElementById("submission-content")?.focus(); return; }
    submitting.current = true;
    try {
      let saved = receipt.current;
      if (!saved) {
        setStage("preparing");
        const comments = csvComments ?? parsePastedComments(commentText);
        const id = caseId.current ?? `user_${crypto.randomUUID().replaceAll("-", "")}`;
        caseId.current = id;
        const payload = await buildUploadCase({ mode, before: before?.file ?? null, after: after.file, additional: mode === "single" ? [] : additional.map((item) => item.file), content, platform, product, comments }, id);
        if (!mounted.current) return;
        setStage("uploading");
        try { saved = await uploadCase(payload.caseData, payload.files); }
        catch (caught) {
          // 上传成功但响应中断时，下次提交可核对已有 Case，不能直接相信冲突编号。
          if (!(caught instanceof ApiClientError) || caught.code !== "CASE_ALREADY_EXISTS") throw caught;
          saved = await getCase(id);
        }
        if (!matchesUpload(saved, payload.caseData)) throw new Error("服务返回的材料身份与本次上传不一致，已停止核验。");
        receipt.current = saved;
        if (mounted.current) setUploaded(true);
      }
      if (!mounted.current) return;
      setStage("analyzing");
      const run = await analyzeCase(saved.case_id);
      if (run.case_id !== saved.case_id) throw new Error("核验结果与本次材料不匹配，已停止打开报告。");
      if (!mounted.current) return;
      rememberSubmission({ version: 1, runId: run.run_id, caseId: saved.case_id, focus, note: note.trim() });
      navigate(`/analysis/${encodeURIComponent(run.run_id)}`, { state: { run } });
    } catch (caught) { if (mounted.current) setError(messageFor(caught)); }
    finally { submitting.current = false; if (mounted.current) setStage("idle"); }
  }

  const busy = stage !== "idle" || csvReading;
  const ready = profile === "local_fixture" || profile === "local_fallback";
  const commentCount = csvComments?.length ?? commentText.split(/\r?\n/).filter((line) => line.trim()).length;

  return (
    <div className="page-stack submission-page">
      <Link className="text-link breadcrumb" to="/home"><ArrowLeft size={15} />返回品牌首页</Link>
      <header className="task-intro"><div><h1>从一条内容开始。</h1><p>提交你看到的图片、帖子原文与评论，<br />把需要核对的材料放在一起。</p><div className="task-start"><a className="text-link" href="#submission-form">填写我的材料<ArrowRight size={16} /></a><Link className="text-link" to="/examples">体验演示案例<ArrowRight size={16} /></Link></div></div><ModelFoundation /></header>
      <div className="notice" role="status"><Upload size={19} /><div><strong>{profile === "local_fixture" ? "当前为固定演示环境" : profile === "local_fallback" ? "材料将交给本机核验服务" : profile === "checking" ? "正在连接核验服务" : "核验服务尚未连接"}</strong><span>{profile === "local_fixture" ? "可以上传自己的材料并体验完整流程；当前报告仍是固定演示，未运行真实模型，不代表材料的真假判断。" : profile === "local_fallback" ? "报告以实际执行记录和证据为准。上传本身不会证明功效或真实性。" : "可先整理材料，连接服务后再提交。"}</span>{profile === "unavailable" && <button type="button" className="text-button" onClick={() => { setProfile("checking"); setHealthRetry((value) => value + 1); }}>重新连接</button>}</div></div>
      <form className="submission-form" id="submission-form" onSubmit={(event) => void submit(event)} noValidate>
        <fieldset className="submission-fields" disabled={busy}>
          <legend className="sr-only">你的核验材料</legend>
          <div className="submission-materials">
            <section aria-labelledby="submission-images-title"><h2 id="submission-images-title">上传图片</h2><div className="reading-focus image-input-mode" role="group" aria-label="图片输入方式">{([{ value: "pair", label: "前后图核验" }, { value: "single", label: "单图核验" }] as const).map((item) => <label key={item.value}><input type="radio" name="image-input-mode" value={item.value} checked={mode === item.value} onChange={() => { setMode(item.value); changed(); }} />{item.label}</label>)}</div><p id="submission-images-help" className="field-help">{mode === "single" ? "提交一张帖子配图或宣称截图；单图不执行人脸前后几何比较，报告会说明缺少的证据。" : "需要一张使用前图片和一张使用后图片。"}保留完整画面，系统不会压缩或修改文件；支持 JPG、PNG、WebP，每张最多 50 MB。</p><div className={`upload-pair${mode === "single" ? " single" : ""}`}>{(mode === "single" ? ["after"] as const : ["before", "after"] as const).map((role) => {
              const picture = role === "before" ? before : after;
              const label = mode === "single" ? "待核验图片" : role === "before" ? "使用前图片" : "使用后图片";
              return <div className="upload-field" key={role}><label htmlFor={`upload-${role}`}>{label}<span>必填</span></label><div className="upload-preview">{picture?.url ? <img src={picture.url} alt={`${label}预览`} /> : <><ImagePlus size={28} strokeWidth={1.3} /><span>选择原始图片</span></>}</div><input type="file" id={`upload-${role}`} ref={role === "before" ? beforeInput : afterInput} accept={FILE_TYPES} aria-describedby="submission-images-help" onChange={(event) => choosePicture(event, role)} />{picture && <div className="selected-file"><span>{picture.file.name}</span><button type="button" aria-label={`移除${label}`} onClick={() => removePicture(role)}><X size={15} /></button></div>}</div>;
            })}</div>{mode === "pair" && <details className="submission-extra"><summary>添加补充图片（可选，最多 4 张）</summary><label htmlFor="upload-additional" className="field-help">产品包装、宣称截图或其他配图</label><input type="file" id="upload-additional" multiple accept={FILE_TYPES} onChange={chooseAdditional} /><ul className="additional-file-list">{additional.map((item, index) => <li key={item.url ?? index}><span>{item.file.name}</span><button type="button" aria-label={`移除补充图片 ${index + 1}`} onClick={() => { release(item); setAdditional(additional.filter((_, i) => i !== index)); changed(); }}><X size={15} /></button></li>)}</ul></details>}</section>
            <section className="submission-copy" aria-labelledby="submission-copy-title"><h2 id="submission-copy-title">填写原文</h2><label htmlFor="submission-content">帖子原文或功效宣称 <span>必填</span></label><p id="content-help" className="field-help">粘贴内容原文，例如它宣称多久见效、有哪些变化。不要把你的问题混在原文中。</p><textarea id="submission-content" rows={7} maxLength={MAX_CONTENT_LENGTH} value={content} aria-describedby="content-help" onChange={(event) => { setContent(event.target.value); changed(); }} placeholder="粘贴你希望核验的美妆内容原文…" /><small className="field-counter">{content.length} / {MAX_CONTENT_LENGTH} 字</small><div className="submission-metadata"><div><label htmlFor="submission-platform">来源平台 <span>选填</span></label><input id="submission-platform" maxLength={80} value={platform} onChange={(event) => { setPlatform(event.target.value); changed(); }} placeholder="例如：社交平台、商品详情页" /></div><div><label htmlFor="submission-product">产品名称 <span>选填</span></label><input id="submission-product" maxLength={120} value={product} onChange={(event) => { setProduct(event.target.value); changed(); }} placeholder="材料中提到的产品" /></div></div></section>
          </div>
          <section className="submission-comments" aria-labelledby="submission-comments-title"><div className="submission-section-header"><div><h2 id="submission-comments-title">补充评论</h2><p className="field-help">选填，最多 {MAX_COMMENTS} 条。没有评论时，报告会说明该方向缺少材料。</p></div><span>{commentCount} 条评论</span></div>{csvComments ? <div className="csv-preview"><strong>已导入 {csvName}</strong><p>共 {csvComments.length} 条；{csvComments.filter((row) => row.timestamp).length} 条带时间，{csvComments.filter((row) => row.rating !== null).length} 条带评分。</p><ol>{csvComments.slice(0, 5).map((row, index) => <li key={index}>{row.text}</li>)}</ol>{csvComments.length > 5 && <small>这里只预览前 5 条，提交会包含全部 {csvComments.length} 条。</small>}<button type="button" className="text-button" onClick={() => { setCsvComments(null); setCsvName(""); changed(); }}>改为粘贴评论</button></div> : <><label htmlFor="submission-comments">粘贴评论，一行一条</label><textarea id="submission-comments" rows={4} value={commentText} maxLength={MAX_COMMENTS * 2001} onChange={(event) => { setCommentText(event.target.value); changed(); }} placeholder="复制评论原文，每条独立一行；无需填写账号信息。" /></>}<details className="submission-extra"><summary>导入带时间或评分的 CSV 评论</summary><p className="field-help">文件使用 UTF-8 编码。text 是评论原文；timestamp、rating、account 可留空。无时区的时间按北京时间处理。账号列只上传其哈希，不上传原标识。</p><a className="text-link" download="TrustLens-comments-template.csv" href={`data:text/csv;charset=utf-8,${encodeURIComponent("\uFEFFtext,timestamp,rating,account\r\n")}`}>下载空白模板</a><label htmlFor="comments-csv">选择 CSV 文件</label><input id="comments-csv" type="file" accept=".csv,text/csv" onChange={(event) => void importComments(event)} /><p className="field-help">时间示例：2026-10-13 10:30；评分范围：0—5。导入成功后将使用 CSV 内容替代逐行粘贴的内容。</p></details></section>
          <section className="submission-context" aria-labelledby="submission-context-title"><h2 id="submission-context-title">你想重点看什么？</h2><p className="field-help">这决定报告中优先展示哪类已有证据，不改变模型判断或执行范围。</p><div className="reading-focus" role="group" aria-label="报告阅读重点">{Object.entries(focusLabels).map(([value, label]) => <label key={value}><input type="radio" name="reading-focus" value={value} checked={focus === value} onChange={() => setFocus(value as ReadingFocus)} />{label}</label>)}</div><label htmlFor="submission-note">特别想核对的地方 <span>选填</span></label><textarea id="submission-note" rows={2} maxLength={600} value={note} onChange={(event) => setNote(event.target.value)} placeholder="例如：我想重点看前后图是否存在修图线索。" /><p className="field-help">这段说明与原文分开，在本次浏览器会话的报告中供你对照查看；当前不提供任意问题的自动问答。</p></section>
        </fieldset>
        {error && <div className="submission-error" role="alert"><strong>材料还未完成核验</strong><p>{error}</p>{uploaded && <small>材料已上传。未修改材料时，再次提交只重试核验，不会重复上传。</small>}</div>}
        <div className="submission-actions"><div><button type="submit" className="button primary" disabled={!ready || busy}>{busy && <span className="button-spinner" />}{csvReading ? "正在读取评论文件" : stages[stage]}{!busy && <ArrowRight size={18} />}</button>{busy && <p role="status">{csvReading ? "正在校验 CSV 的评论与字段。" : stages[stage]}</p>}</div><p className="field-help">提交后查看判断、证据与下一步建议。<br />请提交你有权使用的材料；图片中的隐私元数据可能被服务拒绝。</p></div>
      </form>
    </div>
  );
}
