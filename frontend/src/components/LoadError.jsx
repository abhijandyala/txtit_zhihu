import { RotateCcw } from "lucide-react";
import { Button } from "./ui/button";
import { useT } from "../i18n";

// A page whose data couldn't be loaded: say so, with the reason and a retry (never an empty state or endless spinner).
export default function LoadError({ error, onRetry }) {
  const { t } = useT();
  return (
    <div className="flex h-full min-h-[50vh] flex-col items-center justify-center gap-3 p-8 text-center" data-testid="load-error" role="alert">
      <p className="font-display text-lg font-semibold text-slate-900">{t("common.loadFailed")}</p>
      {error && <p className="max-w-md text-sm text-slate-500">{error}</p>}
      {onRetry && (
        <Button variant="outline" onClick={onRetry} data-testid="load-retry">
          <RotateCcw className="mr-2 h-4 w-4" /> {t("common.retry")}
        </Button>
      )}
    </div>
  );
}
