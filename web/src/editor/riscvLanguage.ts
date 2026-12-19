// RISC-V assembly syntax highlighting (GNU as style: labels end with ":", # comments).
import { StreamLanguage } from "@codemirror/language";

const MNEMONICS = new Set(
  ("lui auipc jal jalr beq bne blt bge bltu bgeu lb lh lw lbu lhu sb sh sw addi slti sltiu xori ori andi " +
    "slli srli srai add sub sll slt sltu xor srl sra or and fence ecall ebreak mul mulh mulhsu mulhu div " +
    "divu rem remu nop li la mv not neg seqz snez sltz sgtz beqz bnez blez bgez bltz bgtz bgt ble bgtu " +
    "bleu j jr ret call tail").split(" "),
);
const REGISTER = /^(zero|ra|sp|gp|tp|fp|t[0-6]|s[0-9]|s1[01]|a[0-7]|x([0-9]|[12][0-9]|3[01]))\b/i;

interface LineState {
  sawMnemonic: boolean;
}

export const riscvLanguage = StreamLanguage.define<LineState>({
  name: "riscv",
  startState: () => ({ sawMnemonic: false }),
  token(stream, state) {
    if (stream.sol()) state.sawMnemonic = false;
    if (stream.eatSpace()) return null;
    if (stream.match(/^[#;].*/)) return "comment";
    if (stream.match(/^"(?:[^"\\]|\\.)*"?/)) return "string";
    if (stream.match(/^'(?:[^'\\]|\\.)'/)) return "string";
    if (!state.sawMnemonic && stream.match(/^[A-Za-z_.$][\w.$]*(?=\s*:)/)) return "labelName";
    if (stream.match(/^:/)) return "punctuation";
    if (stream.match(/^%(hi|lo)\b/i)) return "operator";
    if (!state.sawMnemonic && stream.match(/^\.[A-Za-z]+/)) {
      state.sawMnemonic = true;
      return "meta";
    }
    if (!state.sawMnemonic) {
      const word = stream.match(/^[A-Za-z_.$][\w.$]*/) as RegExpMatchArray | null;
      if (word) {
        state.sawMnemonic = true;
        return MNEMONICS.has(word[0].toLowerCase()) ? "keyword" : "invalid";
      }
    }
    if (stream.match(REGISTER)) return "variableName.special";
    if (stream.match(/^-?(0x[0-9a-f]+|0b[01]+|\d+)\b/i)) return "number";
    if (stream.match(/^[A-Za-z_.$][\w.$]*/)) return "variableName";
    stream.next();
    return "punctuation";
  },
});
