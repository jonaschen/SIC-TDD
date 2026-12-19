import { type ReactNode, useState } from "react";

/** A small segmented control that shows one of several panels (choice kept in localStorage). */
export function PanelSwitch({ id, options }: { id: string; options: { key: string; label: string; render: () => ReactNode }[] }) {
  const storageKey = `cpusim.switch.${id}`;
  const [selected, setSelected] = useState(() => localStorage.getItem(storageKey) ?? options[0].key);
  const current = options.find((o) => o.key === selected) ?? options[0];
  const choose = (key: string) => {
    localStorage.setItem(storageKey, key);
    setSelected(key);
  };
  return (
    <div className="panel-switch">
      <div className="seg switch-tabs" role="tablist">
        {options.map((o) => (
          <button key={o.key} role="tab" aria-selected={o.key === current.key} className={o.key === current.key ? "on" : ""}
            onClick={() => choose(o.key)} data-testid={`switch-${o.key}`}>
            {o.label}
          </button>
        ))}
      </div>
      {current.render()}
    </div>
  );
}
