import { useStore } from "../store";
import { useT } from "./useT";

export function StatusBar() {
  const t = useT();
  const { status, view, dirty, assembly } = useStore();
  const showDirty = dirty && assembly?.ok && status.tone !== "error";
  return (
    <footer className="statusbar">
      <span className={`status ${showDirty ? "warn" : status.tone}`} data-testid="status">
        {showDirty ? t("status.dirty") : t(status.key)}
        {!showDirty && status.detail ? `: ${status.detail}` : ""}
      </span>
      <span className="grow" />
      {view && (
        <span className="stats mono">
          {t("stats.retired")} {view.stats.retired} · {t("stats.cycles")} {view.stats.cycles} · {t("stats.cpi")}{" "}
          {view.stats.cpi?.toFixed(2) ?? "—"}
        </span>
      )}
    </footer>
  );
}
