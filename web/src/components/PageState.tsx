import { AlertCircle, Inbox, LoaderCircle, RotateCcw } from "lucide-react";

interface ErrorStateProps {
  code?: string;
  message: string;
  onRetry?: () => void;
}

export function LoadingState({ label = "正在读取数据" }: { label?: string }) {
  return (
    <div className="page-state" role="status">
      <LoaderCircle className="spin" size={24} />
      <strong>{label}</strong>
      <span>请稍候，页面会在数据就绪后自动更新。</span>
    </div>
  );
}

export function ErrorState({ code, message, onRetry }: ErrorStateProps) {
  return (
    <div className="page-state error-state" role="alert">
      <AlertCircle size={25} />
      <strong>这次请求未能完成</strong>
      <span>{message}</span>
      {code && <details className="error-code"><summary>查看错误编号</summary><code>{code}</code></details>}
      {onRetry && (
        <button className="button secondary" type="button" onClick={onRetry}>
          <RotateCcw size={16} /> 重新尝试
        </button>
      )}
    </div>
  );
}

export function EmptyState({ message }: { message: string }) {
  return (
    <div className="page-state">
      <Inbox size={25} />
      <strong>暂无数据</strong>
      <span>{message}</span>
    </div>
  );
}
