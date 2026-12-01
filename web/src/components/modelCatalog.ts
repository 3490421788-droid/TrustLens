// 主/备角色依据技术路线和 runtime_profiles；许可依据 MODEL_MANIFEST，不表示权重交付已获批准。
export const modelCatalog = [
  { name: "Qwen3.5-9B", task: "主模型：理解宣称，组织证据与建议", detail: "正式应用采用 9B + LoRA 路线，适配结构化证据表达，结合检索与图像线索复核宣称和图文关系。", license: "Apache-2.0", source: "https://huggingface.co/Qwen/Qwen3.5-9B" },
  { name: "Qwen3.5-4B", task: "本地模型：联调与低显存保底", detail: "在本地以 4bit / NF4 配置支持联调与保底演示，复用核验接口与证据合同；正式应用主模型为 9B。", license: "Apache-2.0", source: "https://huggingface.co/Qwen/Qwen3.5-4B" },
  { name: "BGE-M3", task: "寻找依据，比较评论", detail: "检索相关材料，并为评论的语义比较提供向量。", license: "MIT", source: "https://huggingface.co/BAAI/bge-m3" },
  { name: "bge-reranker-v2-m3", task: "筛选更相关的检索材料", detail: "对检索候选重排；检索不到不等于依据不存在。", license: "Apache-2.0", source: "https://huggingface.co/BAAI/bge-reranker-v2-m3" },
  { name: "PP-OCRv6", task: "读出配图中的文字", detail: "提取文字与坐标，为宣称核验提供输入。", license: "Apache-2.0", source: "https://github.com/PaddlePaddle/PaddleOCR" },
  { name: "MediaPipe Face Landmarker", task: "比较前后图几何变化", detail: "定位人脸关键点并对齐；不进行身份识别。", license: "Apache-2.0", source: "https://github.com/google-ai-edge/mediapipe" },
  { name: "IML-ViT", task: "提供局部篡改信号", detail: "输出局部取证结果，不能替代像素级金标准。", license: "MIT（代码）", source: "https://github.com/SunnyHaze/IML-ViT" },
  { name: "CO-SPY / AIDE", task: "提供图像生成信号", detail: "从不同方法观察 AIGC 信号；压缩和缩放会影响原始分数。", license: "MIT（代码）", source: "https://github.com/Megum1/CO-SPY", otherSource: "https://github.com/shilinyan99/AIDE" },
  { name: "SigLIP 2", task: "比较图片与文字表达", detail: "提供图文匹配信号，结合 Qwen 及上游证据复核。", license: "Apache-2.0", source: "https://huggingface.co/google/siglip2-so400m-patch14-384" },
] as const;

export const methodLabels: Record<string, string> = {
  mediapipe_alignment_v1: "前后图几何比较",
  co_spy_progan_fusion_v1: "图像生成信号",
  aide_progan_classifier_v1: "图像频域分析",
  bge_m3_hdbscan_review_forensics_v1: "评论重复与行为信号",
  ppocr_v6_text_extraction_v1: "配图文字提取",
  claim_verification_rag_v1: "功效依据检索与复核",
  bge_m3_reranker_qwen_claim_rag_v1: "功效依据检索与复核",
  siglip2_qwen_cross_modal_v1: "图文关系复核",
  ppocr_v6_adapter_v1: "配图文字提取",
  demo_fixture_v1: "固定接口演示",
};

export const runtimeLabels: Record<string, string> = {
  checking: "正在连接服务",
  unavailable: "核验服务未连接",
  local_fixture: "固定演示模式",
  local_fallback: "本机实时核验",
  server_standard: "服务器核验",
};
