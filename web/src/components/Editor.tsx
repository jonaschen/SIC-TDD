import { defaultKeymap, history, historyKeymap } from "@codemirror/commands";
import { setDiagnostics } from "@codemirror/lint";
import { Compartment, RangeSet, StateEffect, StateField } from "@codemirror/state";
import {
  Decoration,
  type DecorationSet,
  EditorView,
  GutterMarker,
  gutter,
  highlightActiveLine,
  keymap,
  lineNumbers,
} from "@codemirror/view";
import { useEffect, useRef } from "react";
import { riscvLanguage } from "../editor/riscvLanguage";
import { sicHighlight, sicLanguage } from "../editor/sicLanguage";
import type { AssemblyResult } from "../sim/types";

const setBreakpoints = StateEffect.define<number[]>();
const languageSlot = new Compartment();
const languageFor = (isa: string) => (isa === "rv32i" ? riscvLanguage : sicLanguage);
const setPcLine = StateEffect.define<number | null>();

class BreakpointMarker extends GutterMarker {
  toDOM() {
    const dot = document.createElement("span");
    dot.className = "bp-dot";
    dot.textContent = "●";
    return dot;
  }
}
const breakpointMarker = new BreakpointMarker();

const breakpointField = StateField.define<RangeSet<GutterMarker>>({
  create: () => RangeSet.empty,
  update(value, tr) {
    for (const effect of tr.effects) {
      if (effect.is(setBreakpoints)) {
        const doc = tr.state.doc;
        const markers = effect.value
          .filter((line) => line >= 1 && line <= doc.lines)
          .sort((a, b) => a - b)
          .map((line) => breakpointMarker.range(doc.line(line).from));
        return RangeSet.of(markers);
      }
    }
    return value.map(tr.changes);
  },
});

const pcLineField = StateField.define<DecorationSet>({
  create: () => Decoration.none,
  update(value, tr) {
    for (const effect of tr.effects) {
      if (effect.is(setPcLine)) {
        const line = effect.value;
        if (line === null || line > tr.state.doc.lines) return Decoration.none;
        return Decoration.set([Decoration.line({ class: "cm-pc-line" }).range(tr.state.doc.line(line).from)]);
      }
    }
    return value.map(tr.changes);
  },
  provide: (field) => EditorView.decorations.from(field),
});

interface Props {
  source: string;
  onChange(source: string): void;
  breakpoints: Set<number>;
  onToggleBreakpoint(line: number): void;
  pcLine: number | null;
  assembly: AssemblyResult | null;
  isa?: string;
}

export function Editor({ source, onChange, breakpoints, onToggleBreakpoint, pcLine, assembly, isa = "sic" }: Props) {
  const host = useRef<HTMLDivElement>(null);
  const view = useRef<EditorView | null>(null);
  const callbacks = useRef({ onChange, onToggleBreakpoint });
  callbacks.current = { onChange, onToggleBreakpoint };

  useEffect(() => {
    const editor = new EditorView({
      parent: host.current!,
      doc: source,
      extensions: [
        breakpointField,
        gutter({
          class: "cm-breakpoints",
          markers: (v) => v.state.field(breakpointField),
          initialSpacer: () => breakpointMarker,
          renderEmptyElements: true,
          domEventHandlers: {
            mousedown(v, line) {
              callbacks.current.onToggleBreakpoint(v.state.doc.lineAt(line.from).number);
              return true;
            },
          },
        }),
        lineNumbers(),
        history(),
        keymap.of([...defaultKeymap, ...historyKeymap]),
        highlightActiveLine(),
        pcLineField,
        languageSlot.of(languageFor(isa)),
        sicHighlight,
        EditorView.updateListener.of((update) => {
          if (update.docChanged) callbacks.current.onChange(update.state.doc.toString());
        }),
      ],
    });
    view.current = editor;
    return () => editor.destroy();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    view.current?.dispatch({ effects: languageSlot.reconfigure(languageFor(isa)) });
  }, [isa]);

  // External source changes (e.g. loading an example).
  useEffect(() => {
    const editor = view.current;
    if (editor && editor.state.doc.toString() !== source) {
      editor.dispatch({ changes: { from: 0, to: editor.state.doc.length, insert: source } });
    }
  }, [source]);

  useEffect(() => {
    view.current?.dispatch({ effects: setBreakpoints.of([...breakpoints]) });
  }, [breakpoints, source]);

  useEffect(() => {
    view.current?.dispatch({ effects: setPcLine.of(pcLine) });
    if (pcLine !== null && view.current && pcLine <= view.current.state.doc.lines) {
      const pos = view.current.state.doc.line(pcLine).from;
      view.current.dispatch({ effects: EditorView.scrollIntoView(pos, { y: "nearest" }) });
    }
  }, [pcLine]);

  useEffect(() => {
    const editor = view.current;
    if (!editor) return;
    const doc = editor.state.doc;
    const diagnostics = (assembly?.errors ?? [])
      .filter((e) => e.line >= 1 && e.line <= doc.lines)
      .map((e) => ({ from: doc.line(e.line).from, to: doc.line(e.line).to, severity: "error" as const, message: e.message }));
    editor.dispatch(setDiagnostics(editor.state, diagnostics));
  }, [assembly]);

  return <div className="editor" ref={host} data-testid="editor" />;
}
