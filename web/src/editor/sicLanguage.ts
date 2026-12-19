// SIC and SIC/XE assembly syntax highlighting (a CodeMirror stream parser).
import { HighlightStyle, StreamLanguage, syntaxHighlighting } from "@codemirror/language";
import { tags } from "@lezer/highlight";

const MNEMONICS = new Set(
  ("ADD AND COMP DIV J JEQ JGT JLT JSUB LDA LDCH LDL LDX MUL OR RD RSUB STA STCH STL STSW STX SUB TD TIX WD " +
    "LPS SVC " +
    // SIC/XE
    "LDB LDS LDT LDF STB STS STT STF ADDF SUBF MULF DIVF COMPF FIX FLOAT NORM ADDR SUBR MULR DIVR " +
    "COMPR SHIFTL SHIFTR RMO CLEAR TIXR STI SSK SIO HIO TIO").split(" "),
);
const DIRECTIVES = new Set(["START", "END", "BYTE", "WORD", "RESB", "RESW", "BASE", "NOBASE", "EQU", "ORG", "LTORG"]);
const NO_OPERAND = new Set(["RSUB"]); // anything after these is a comment

interface LineState {
  field: number; // 0 = label, 1 = mnemonic, 2 = operand, 3 = comment
}

export const sicLanguage = StreamLanguage.define<LineState>({
  name: "sic",
  startState: () => ({ field: 0 }),
  token(stream, state) {
    if (stream.sol()) {
      state.field = 0;
      if (stream.match(/^\s*\./)) {
        stream.skipToEnd();
        return "comment";
      }
      if (stream.eatSpace()) state.field = 1; // no label
    }
    if (stream.eatSpace()) {
      state.field++;
      return null;
    }
    if (state.field >= 3) {
      stream.skipToEnd();
      return "comment";
    }
    if (state.field === 2 && stream.match(/^[CX]'[^']*'?/i)) return "string";
    if (state.field === 2 && stream.match(/^=(?:[CX]'[^']*'?|\d+)/i)) return "string"; // literal
    if (state.field === 2 && stream.match(/^[#@]/)) return "operator"; // immediate / indirect
    if (state.field === 1 && stream.match(/^\+(?=\S)/)) return "operator"; // format 4
    const word = stream.match(/^[^\s,]+/) as RegExpMatchArray | null;
    if (!word) {
      stream.next();
      return state.field === 2 ? "punctuation" : null;
    }
    const text = word[0].toUpperCase();
    if (state.field === 0) return "labelName";
    if (state.field === 1) {
      if (NO_OPERAND.has(text)) state.field = 2; // the next field is already the comment
      return MNEMONICS.has(text) ? "keyword" : DIRECTIVES.has(text) ? "meta" : "invalid";
    }
    if (/^-?\d+$/.test(text) || /^[0-9A-F]+$/.test(text)) return "number";
    if (text === "X" && stream.string[stream.start - 1] === ",") return "variableName.special";
    return "variableName";
  },
});

export const sicHighlight = syntaxHighlighting(
  HighlightStyle.define([
    { tag: tags.comment, color: "var(--c-comment)", fontStyle: "italic" },
    { tag: tags.labelName, color: "var(--c-label)", fontWeight: "600" },
    { tag: tags.keyword, color: "var(--c-keyword)", fontWeight: "600" },
    { tag: tags.meta, color: "var(--c-directive)" },
    { tag: tags.string, color: "var(--c-string)" },
    { tag: tags.operator, color: "var(--c-number)", fontWeight: "700" },
    { tag: tags.number, color: "var(--c-number)" },
    { tag: tags.special(tags.variableName), color: "var(--c-keyword)" },
    { tag: tags.invalid, color: "var(--c-error)", textDecoration: "underline wavy" },
  ]),
);
