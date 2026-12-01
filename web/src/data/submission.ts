import type { Case } from "../api/types";

export const MAX_COMMENTS = 200;
export const MAX_COMMENT_LENGTH = 2000;
export const MAX_CONTENT_LENGTH = 20000;
export const FILE_TYPES = ".jpg,.jpeg,.png,.webp";
export const focusLabels = { all: "综合阅读", image: "重点看图片", claim: "重点看宣称", comment: "重点看评论" } as const;
export type ReadingFocus = keyof typeof focusLabels;
export interface CommentDraft { text: string; timestamp: string | null; rating: number | null; account: string | null }
export interface SubmissionContext { version: 1; runId: string; caseId: string; focus: ReadingFocus; note: string }
export interface UploadDraft {
  mode?: "pair" | "single"; before: File | null; after: File; additional: File[]; content: string;
  platform: string; product: string; comments: CommentDraft[];
}

export function readFile(file: File): Promise<ArrayBuffer> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onerror = () => reject(new Error("文件读取失败，请重新选择。"));
    reader.onabort = () => reject(new Error("文件读取已取消。"));
    reader.onload = () => reader.result instanceof ArrayBuffer ? resolve(reader.result) : reject(new Error("无法读取文件。"));
    reader.readAsArrayBuffer(file);
  });
}

async function hash(bytes: ArrayBuffer): Promise<string> {
  if (!crypto.subtle) throw new Error("当前页面无法计算文件身份，请使用本机地址或 HTTPS 打开网页。");
  return Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256", bytes)), (byte) => byte.toString(16).padStart(2, "0")).join("");
}

export function validateImage(file: File): string {
  const extension = file.name.toLowerCase().match(/\.(jpe?g|png|webp)$/)?.[1];
  if (!extension) throw new Error("图片仅支持 JPG、PNG 或 WebP；HEIC 等格式请先导出副本。");
  if (file.size === 0) throw new Error("图片文件为空，请重新选择。");
  if (file.size > 50 * 1024 * 1024) throw new Error("每张图片不能超过 50 MB。请选择合适的原始文件或副本。");
  return extension === "jpeg" ? "jpg" : extension;
}

function validateComments(rows: CommentDraft[]): CommentDraft[] {
  if (rows.length > MAX_COMMENTS) throw new Error(`最多提交 ${MAX_COMMENTS} 条评论，请减少本次输入。`);
  rows.forEach((row, index) => {
    if (!row.text.trim()) throw new Error(`第 ${index + 1} 条评论没有正文。`);
    if (row.text.length > MAX_COMMENT_LENGTH) throw new Error(`第 ${index + 1} 条评论超过 ${MAX_COMMENT_LENGTH} 字。`);
  });
  return rows;
}

export function parsePastedComments(text: string): CommentDraft[] {
  return validateComments(text.split(/\r?\n/).map((line) => line.trim()).filter(Boolean).map((value) => ({ text: value, timestamp: null, rating: null, account: null })));
}

// 按 CSV 引号规则解析；带换行或逗号的评论必须放在双引号内。
function csvRows(text: string): string[][] {
  const rows: string[][] = [];
  let row: string[] = [], field = "", quoted = false, closed = false;
  for (let i = 0; i < text.length; i++) {
    const char = text[i];
    if (quoted) {
      if (char === '"' && text[i + 1] === '"') { field += '"'; i++; }
      else if (char === '"') { quoted = false; closed = true; }
      else field += char;
    } else if (char === '"') {
      if (field || closed) throw new Error("CSV 引号位置不正确，请按模板整理文件。");
      quoted = true;
    } else if (char === ",") { row.push(field); field = ""; closed = false; }
    else if (char === "\n" || char === "\r") {
      if (char === "\r" && text[i + 1] === "\n") i++;
      row.push(field); rows.push(row); row = []; field = ""; closed = false;
    } else {
      if (closed && !/\s/.test(char)) throw new Error("CSV 引号后存在多余内容。");
      if (!closed) field += char;
    }
  }
  if (quoted) throw new Error("CSV 有未闭合的双引号。");
  if (field || row.length || closed) { row.push(field); rows.push(row); }
  return rows.filter((item) => item.some((cell) => cell.trim()));
}

export function parseCommentTime(value: string): string | null {
  if (!value.trim()) return null;
  const match = value.trim().match(/^(\d{4})-(\d{2})-(\d{2})[ T](\d{2}):(\d{2})(?::(\d{2}))?(Z|[+-]\d{2}:\d{2})?$/);
  if (!match) throw new Error("时间请使用 2026-10-13 10:30 或带时区的 ISO 日期。");
  const [, y, mo, d, h, mi, s = "0", zone = "+08:00"] = match;
  const parts = [y, mo, d, h, mi, s].map(Number);
  const [year, month, day, hour, minute, second] = parts;
  const date = new Date(Date.UTC(year, month - 1, day, hour, minute, second));
  if (year < 100 || date.getUTCFullYear() !== year || date.getUTCMonth() !== month - 1 || date.getUTCDate() !== day || date.getUTCHours() !== hour || date.getUTCMinutes() !== minute || date.getUTCSeconds() !== second) throw new Error("评论时间中的日期或时刻无效。");
  const zoneHours = zone === "Z" ? 0 : Number(zone.slice(1, 3));
  const zoneMinutes = zone === "Z" ? 0 : Number(zone.slice(4, 6));
  if (zoneHours > 14 || zoneMinutes > 59 || (zoneHours === 14 && zoneMinutes > 0)) throw new Error("评论时间的时区无效。");
  const offset = (zoneHours * 60 + zoneMinutes) * (zone.startsWith("-") ? -1 : 1);
  return new Date(date.getTime() - offset * 60000).toISOString();
}

export function parseCommentCsv(text: string): CommentDraft[] {
  const rows = csvRows(text.replace(/^\uFEFF/, ""));
  const aliases: Record<string, string> = { text: "text", comment: "text", 评论: "text", 评论内容: "text", timestamp: "timestamp", 时间: "timestamp", rating: "rating", 评分: "rating", account: "account", 账号: "account" };
  const names = rows.shift()?.map((item) => item.trim().toLowerCase());
  if (!names || names.some((item) => !Object.hasOwn(aliases, item))) throw new Error("CSV 需要评论列；可用列为 text、timestamp、rating、account，请参考下载模板。");
  const header = names.map((item) => aliases[item]);
  if (!header.includes("text") || new Set(header).size !== header.length) throw new Error("CSV 需要且只能有一列评论原文，各列不能重复。");
  const result = rows.map((row, index) => {
    if (row.length !== header.length) throw new Error(`第 ${index + 1} 条评论的列数与表头不一致。`);
    const values = Object.fromEntries(header.map((name, i) => [name, row[i].trim()]));
    const rating = values.rating ? Number(values.rating) : null;
    if (rating !== null && (!Number.isFinite(rating) || rating < 0 || rating > 5)) throw new Error(`第 ${index + 1} 条评论的评分应在 0—5 之间。`);
    let timestamp: string | null;
    try { timestamp = parseCommentTime(values.timestamp ?? ""); } catch (error) { throw new Error(`第 ${index + 1} 条评论：${error instanceof Error ? error.message : "时间无效"}`, { cause: error }); }
    return { text: values.text, timestamp, rating, account: values.account || null };
  });
  if (!result.length) throw new Error("CSV 中没有评论，请填写后再导入。");
  return validateComments(result);
}

export async function buildUploadCase(draft: UploadDraft, caseId: string): Promise<{ caseData: Case; files: Array<{ file: File; name: string }> }> {
  const content = draft.content.trim();
  if (!content || content.length > MAX_CONTENT_LENGTH) throw new Error(`请填写帖子原文或功效宣称，最多 ${MAX_CONTENT_LENGTH} 字。`);
  if (draft.additional.length > 4) throw new Error("本次最多上传 6 张图片，包括前后图和 4 张补充图片。");
  const single = draft.mode === "single";
  if (!single && !draft.before) throw new Error("请选择使用前和使用后两张图片。");
  const input: File[] = single ? [draft.after] : [draft.before!, draft.after, ...draft.additional];
  if (input.reduce((sum, file) => sum + file.size, 0) > 150 * 1024 * 1024) throw new Error("本次图片总大小不能超过 150 MB。");
  const files = input.map((file, index) => ({ file, name: `${single ? "image" : index === 0 ? "before" : index === 1 ? "after" : `detail_${index - 1}`}.${validateImage(file)}` }));
  const images = [];
  // 逐个读取，避免同时把多张大图片载入内存。
  for (let index = 0; index < files.length; index++) {
    const { file, name } = files[index];
    images.push({ image_id: `img_${String(index + 1).padStart(2, "0")}`, path: name, role: single ? "image" : index === 0 ? "before" : index === 1 ? "after" : "detail", sha256: await hash(await readFile(file)) });
  }
  const platform = draft.platform.trim() || "用户提交";
  const comments = [];
  for (const [index, row] of validateComments(draft.comments).entries()) {
    comments.push({ comment_id: `comment_${String(index + 1).padStart(3, "0")}`, text: row.text.trim(), timestamp: row.timestamp, rating: row.rating, account_id_hash: row.account ? `sha256:${await hash(new TextEncoder().encode(`${platform}\n${row.account}`).buffer)}` : null });
  }
  const caseData: Case = { schema_version: "1.0", case_id: caseId, source_type: "user_upload", post: { content, images }, comments, metadata: { platform, product_name: draft.product.trim() || null, ingested_at: new Date().toISOString() } };
  if (new TextEncoder().encode(JSON.stringify(caseData)).byteLength > 1024 * 1024) throw new Error("原文与评论总量过大，请减少本次材料。");
  return { caseData, files };
}

export function rememberSubmission(context: SubmissionContext) {
  try { sessionStorage.setItem(`trustlens:submission:${context.runId}`, JSON.stringify(context)); } catch { /* 存储关闭不阻挡真实上传与报告。 */ }
}

// 回执必须对应同一份材料；服务序列化时区的写法可能不同，因此比较实际时刻。
export function matchesUpload(stored: Case, expected: Case): boolean {
  return stored.case_id === expected.case_id && stored.source_type === "user_upload" && stored.post.content === expected.post.content
    && stored.metadata.platform === expected.metadata.platform && stored.metadata.product_name === expected.metadata.product_name
    && stored.post.images.length === expected.post.images.length && expected.post.images.every((image) => stored.post.images.some((item) => item.image_id === image.image_id && item.path === image.path && item.role === image.role && item.sha256 === image.sha256))
    && stored.comments.length === expected.comments.length && expected.comments.every((comment) => stored.comments.some((item) => item.comment_id === comment.comment_id && item.text === comment.text && item.rating === comment.rating && item.account_id_hash === comment.account_id_hash && (item.timestamp === comment.timestamp || (item.timestamp !== null && comment.timestamp !== null && Date.parse(item.timestamp) === Date.parse(comment.timestamp)))));
}

export function getSubmission(runId: string, caseId: string): SubmissionContext | null {
  try {
    const value = JSON.parse(sessionStorage.getItem(`trustlens:submission:${runId}`) ?? "null") as Partial<SubmissionContext> | null;
    if (!value || value.version !== 1 || value.runId !== runId || value.caseId !== caseId || !value.focus || !Object.hasOwn(focusLabels, value.focus) || typeof value.note !== "string" || value.note.length > 600) return null;
    return value as SubmissionContext;
  } catch { return null; }
}
