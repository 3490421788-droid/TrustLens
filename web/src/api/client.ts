import type { Case, Evidence, HealthResponse, ReplayList, ReplayPayload, Report, Run } from "./types";

interface BusinessErrorBody {
  error?: { code?: string; message?: string };
}

interface ValidationErrorBody {
  detail?: Array<{ loc?: Array<string | number>; msg?: string }>;
}

export class ApiClientError extends Error {
  readonly code: string;
  readonly status: number;

  constructor(code: string, message: string, status: number) {
    super(message);
    this.name = "ApiClientError";
    this.code = code;
    this.status = status;
  }
}

async function parseJson(response: Response): Promise<unknown> {
  try {
    return await response.json();
  } catch {
    throw new ApiClientError(
      "INVALID_RESPONSE",
      "服务返回了无法解析的响应，请检查 API 是否正确启动。",
      response.status,
    );
  }
}

function validationMessage(body: ValidationErrorBody): string | null {
  if (!Array.isArray(body.detail) || body.detail.length === 0) return null;
  return body.detail
    .map((item) => {
      const location = item.loc?.filter((part) => part !== "body").join(".");
      return [location, item.msg].filter(Boolean).join(": ");
    })
    .join("；");
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(path, init);
  } catch {
    throw new ApiClientError(
      "NETWORK_ERROR",
      "无法连接 TrustLens API，请确认 FastAPI 已启动。",
      0,
    );
  }

  const body = await parseJson(response);
  if (!response.ok) {
    const business = body as BusinessErrorBody;
    const validation = validationMessage(body as ValidationErrorBody);
    throw new ApiClientError(
      business.error?.code ?? (validation ? "VALIDATION_ERROR" : "HTTP_ERROR"),
      business.error?.message ?? validation ?? `请求失败（HTTP ${response.status}）`,
      response.status,
    );
  }
  return body as T;
}

const jsonRequest = (method: "POST", body?: unknown): RequestInit => ({
  method,
  headers: { "Content-Type": "application/json" },
  ...(body === undefined ? {} : { body: JSON.stringify(body) }),
});

export const getHealth = () => request<HealthResponse>("/health");
export const getDatasetCase = (caseId: string) =>
  request<Case>(`/dataset/${encodeURIComponent(caseId)}/case.json`);
export const createCase = (caseData: Case) =>
  request<Case>("/api/cases", jsonRequest("POST", caseData));
export const uploadCase = (caseData: Case, files: Array<{ file: File; name: string }>) => {
  const body = new FormData();
  body.append("case_json", JSON.stringify(caseData));
  for (const { file, name } of files) body.append("files", file, name);
  // 由浏览器生成 multipart boundary，不能手工写 Content-Type。
  return request<Case>("/api/cases/upload", { method: "POST", body });
};
export const getCase = (caseId: string) =>
  request<Case>(`/api/cases/${encodeURIComponent(caseId)}`);
export const analyzeCase = (caseId: string) =>
  request<Run>(
    `/api/cases/${encodeURIComponent(caseId)}/analyze`,
    jsonRequest("POST"),
  );
export const getRun = (runId: string) =>
  request<Run>(`/api/runs/${encodeURIComponent(runId)}`);
export const getReport = (runId: string) =>
  request<Report>(`/api/runs/${encodeURIComponent(runId)}/report`);
export const getEvidence = (runId: string) =>
  request<Evidence[]>(`/api/runs/${encodeURIComponent(runId)}/evidence`);
export const getReplays = () => request<ReplayList>("/api/replays");
export const getReplay = (runId: string) =>
  request<ReplayPayload>(`/api/replays/${encodeURIComponent(runId)}`);
export const replayArtifactUrl = (
  runId: string,
  evidenceId: string,
  artifactId: string,
) => `/api/replays/${encodeURIComponent(runId)}/artifacts/${encodeURIComponent(evidenceId)}/${encodeURIComponent(artifactId)}`;

// 使用运行与证据编号绑定附件，不把磁盘路径暴露为读取参数。
export function runArtifactUrl(runId: string, evidenceId: string, artifactId: string): string {
  return `/api/runs/${encodeURIComponent(runId)}/artifacts/${encodeURIComponent(evidenceId)}/${encodeURIComponent(artifactId)}`;
}
