import { Columns2, ScanLine } from "lucide-react";
import { useId, useState } from "react";

export interface ComparisonImage { id: string; url: string; label: string }

function SourceImage({ image }: { image: ComparisonImage }) {
  const [failed, setFailed] = useState(false);
  return failed
    ? <div className="image-unavailable" role="status">{image.label}暂不可读取</div>
    : <img src={image.url} alt={image.label} onError={() => setFailed(true)} />;
}

export function ImageComparison({ images, selectedId }: { images: ComparisonImage[]; selectedId?: string }) {
  const [mode, setMode] = useState<"pair" | "slider">("pair");
  const [position, setPosition] = useState(50);
  const sliderId = useId();
  if (images.length === 0) return <p className="muted">这条内容没有可读取的图片。</p>;
  const pair = images.slice(0, 2);
  return (
    <div className="comparison">
      {pair.length === 2 && (
        <div className="comparison-toolbar" aria-label="图片查看方式">
          <button type="button" aria-pressed={mode === "pair"} onClick={() => setMode("pair")}><Columns2 size={15} />并排查看</button>
          <button type="button" aria-pressed={mode === "slider"} onClick={() => setMode("slider")}><ScanLine size={15} />滑动对比</button>
        </div>
      )}
      {mode === "slider" && pair.length === 2 ? (
        <div className="comparison-slider">
          <div className="comparison-stage">
            <SourceImage key={pair[1].url} image={pair[1]} />
            <div className="comparison-reveal" style={{ clipPath: `inset(0 ${100 - position}% 0 0)` }}><SourceImage key={pair[0].url} image={pair[0]} /></div>
            <div className="comparison-divider" style={{ left: `${position}%` }} aria-hidden="true"><Columns2 size={16} /></div>
          </div>
          <div className="comparison-range-label"><span>{pair[0].label}</span><span>{pair[1].label}</span></div>
          <label className="sr-only" htmlFor={sliderId}>前后图对比分界</label>
          <input id={sliderId} type="range" min="0" max="100" value={position} onChange={(event) => setPosition(Number(event.target.value))} />
        </div>
      ) : (
        <div className={`comparison-pair${pair.length === 1 ? " single" : ""}`}>
          {pair.map((item) => <figure className={selectedId === item.id ? "related-image" : ""} key={item.url}>
            <SourceImage image={item} />
            <figcaption>{item.label}{selectedId === item.id && <span>关联图片</span>}</figcaption>
          </figure>)}
        </div>
      )}
      {images.length > 2 && <div className="additional-images">{images.slice(2).map((item) => <figure key={item.url}><SourceImage image={item} /><figcaption>{item.label}</figcaption></figure>)}</div>}
      <p className="comparison-note">{images.length === 1 ? "单张图片仅供观察，不能进行前后变化比较。" : "图片对比仅供观察；光照、角度与拍摄条件也会影响观感。"}</p>
    </div>
  );
}
