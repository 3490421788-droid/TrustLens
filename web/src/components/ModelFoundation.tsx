import { ArrowUpRight, Blocks } from "lucide-react";
import { Link } from "react-router-dom";

export function ModelFoundation() {
  return (
    <Link to="/method" className="model-foundation">
      <Blocks size={20} aria-hidden="true" />
      <span><strong>基于开源大模型的核验</strong><small>Qwen3.5-9B 主模型 · BGE-M3</small></span>
      <ArrowUpRight size={18} aria-hidden="true" />
    </Link>
  );
}
