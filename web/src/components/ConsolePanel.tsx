import { useStore } from "../store";
import { useT } from "./useT";

export function ConsolePanel() {
  const t = useT();
  const { view, inputText, setInput } = useStore();
  return (
    <section className="panel console" data-testid="console">
      <header><h2>{t("panel.console")}</h2></header>
      <label className="field">
        <span>{t("console.input")}</span>
        <textarea className="mono" rows={2} value={inputText} onChange={(e) => setInput(e.target.value)}
          data-testid="input" spellCheck={false} />
        {view && <small>{t("console.remaining", { n: view.input_remaining })}</small>}
      </label>
      <div className="field">
        <span>{t("console.output")}</span>
        <pre className="output mono" data-testid="output">{view?.output ?? ""}</pre>
      </div>
    </section>
  );
}
