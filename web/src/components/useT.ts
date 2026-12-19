import { translate, type MessageKey } from "../i18n";
import { useStore } from "../store";

export function useT() {
  const lang = useStore((s) => s.lang);
  return (key: MessageKey, params?: Record<string, string | number>) => translate(lang, key, params);
}
