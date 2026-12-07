import { RotateCcw } from "lucide-react";
import { useT } from "../i18n";

// A page whose data couldn't be loaded: say so, with the reason and a retry (never an empty state or endless spinner).
export default function LoadError({ error, onRetry }) {
  const { t } = useT();
  return (
    <div className="flex h-full min-h-[50vh] items-center justify-center p-5 sm:p-8" data-testid="load-error" role="alert">
      <div className="w-full max-w-md rounded-panel border border-hairline bg-white p-6 text-center sm:p-8">
        <p className="text-2xl font-medium tracking-[-0.02em] text-ink">{t("common.loadFailed")}</p>
        {error && <p className="mt-2 break-words text-[15px] leading-relaxed text-body">{error}</p>}
        {onRetry && (
          <button onClick={onRetry} data-testid="load-retry"
            className="mt-6 inline-flex h-10 items-center justify-center gap-2 rounded-lg bg-ink px-4 text-sm text-white transition-colors hover:bg-slate-800 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ink focus-visible:ring-offset-2">
            <RotateCcw className="h-4 w-4" strokeWidth={1.75} /> {t("common.retry")}
          </button>
        )}
      </div>
    </div>
  );
}
