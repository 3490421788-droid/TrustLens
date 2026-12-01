import { ApiClientError } from "./client";

export function describeError(error: unknown): { code?: string; message: string } {
  if (error instanceof ApiClientError) {
    const messages: Record<string, string> = {
      NETWORK_ERROR: "暂时连接不到核验服务，请检查连接后重试。",
      INVALID_RESPONSE: "核验服务返回的内容暂时无法读取，请稍后重试。",
      OCR_RUNNER_FAILED: "图片中的文字暂时未能读取完成，请稍后重试。",
      XMODAL_RUNNER_FAILED: "图片与文字的联合核验未能完成，请稍后重试。",
      MODEL_NOT_AVAILABLE: "核验服务暂未就绪，请稍后重试或联系服务维护人员。",
      CANDIDATE_REQUEST_BUDGET_EXHAUSTED: "本轮演示的核验次数已用完。已有报告仍可查看，请联系演示人员开启下一轮。",
      CANDIDATE_ANALYSIS_IN_PROGRESS: "已有一份材料正在核验，请等它完成后再提交。",
    };
    return { code: error.code, message: messages[error.code] ?? error.message };
  }
  return { message: "发生未知错误，请重新尝试。" };
}
