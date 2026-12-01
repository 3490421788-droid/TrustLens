import { useState } from "react";

// 加载失败时保留构图与明确占位，不影响任何业务入口。
export function BrandVisual({ src, alt, className = "", priority = false }: {
  src: string; alt: string; className?: string; priority?: boolean;
}) {
  const [failed, setFailed] = useState(false);
  return (
    <div className={`brand-visual ${className}`}>
      {failed ? <div className="brand-image-placeholder"><span>TrustLens</span><p>品牌视觉 · 待替换</p></div>
        : <img src={src} alt={alt} width={1536} height={1024} loading={priority ? "eager" : "lazy"} fetchPriority={priority ? "high" : "auto"} onError={() => setFailed(true)} />}
    </div>
  );
}
