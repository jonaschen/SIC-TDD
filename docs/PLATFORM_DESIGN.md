# 視覺化 CPU 自學平台 — 整體規劃與設計

> 狀態：v0.2（2026-12-19）— P0 已完成，介面以 `DESIGN.md` 描述的實作為準
> 本文件規劃如何把現有的 SIC 模擬器演進為「以教學為目標、可擴充、涵蓋現代 CPU 設計概念」的瀏覽器視覺化自學軟體。
> 確認後將取代 `ROADMAP.md` 的階段規劃；`DESIGN.md` 會在核心重構後同步更新。

---

## 1. 願景與定位

**一句話**：在瀏覽器裡打開就能用，從 Beck 課本的 SIC 出發，一路走到 RISC-V 與現代管線化 CPU，每一個位元的流動都看得見。

| 項目 | 決定 |
|---|---|
| 平台 | 純靜態網站（GitHub Pages 可部署），Python 核心以 **Pyodide** 在瀏覽器 Web Worker 中執行，免安裝、可離線 |
| 對象 | 修「系統程式」「計算機組織／結構」的大學生 |
| 語言 | 繁體中文為主，架構上 i18n，可切換英文 |
| 教學形式 | **引導式課程關卡**：說明 → 範例 → 預測 → 觀察 → 練習 → 自動檢查 |
| CPU 範圍 | ① 可插拔 ISA：SIC → SIC/XE → RV32I；② 可插拔微架構：功能模型 → 多週期 → 5 級管線 → 分支預測 → Cache → （進階）超純量／亂序 |

### 1.1 設計原則

1. **核心與 UI 完全分離**：Python 核心不知道 UI 的存在，只輸出「狀態」與「事件」；任何 UI（Web、CLI、Jupyter）都能接上。
2. **ISA 語意與微架構時序分離**：一條指令「做什麼」只寫一次（ISA 層），「花幾個週期、在管線哪裡卡住」由微架構層決定。新增 ISA 時，既有的管線與 Cache 視覺化可以直接沿用。
3. **一切皆事件**：每次暫存器寫入、記憶體存取、管線推進、Cache 命中都會產生事件，同一份事件流支撐動畫、倒退執行、課程自動檢查與學習分析。
4. **內容即資料**：課程、題目、資料路徑圖都用 Markdown／YAML／JSON 撰寫，新增教材不必改程式碼。
5. **延續 TDD**：核心維持 pytest 的測試驅動開發；每個課程關卡都附參考解答，CI 會自動驗證「解答能通過檢查」。

---

## 2. 課程地圖（學什麼）

以「由抽象到具體、由簡單到現代」排列。每個單元由 3–8 個關卡組成。

| 單元 | 主題 | ISA / 微架構 | 核心視覺化 |
|---|---|---|---|
| U1 | 計算機的基本模型：記憶體、暫存器、取指—解碼—執行 | SIC / 功能模型 | 取指動畫、PC 移動、記憶體格 |
| U2 | SIC 組合語言：載入/儲存、算術、比較與跳躍、`TIX` 迴圈、`JSUB/RSUB` 副程式、I/O | SIC / 功能模型 | 暫存器變化高亮、CC（`<=>`）狀態、呼叫堆疊（L 暫存器） |
| U3 | 系統軟體：兩遍組譯器、目的碼 H/T/E 紀錄、Loader 與重定位 | SIC 工具鏈 | **組譯過程逐行動畫**：LOCCTR、SYMTAB 長出來、目的碼產生 |
| U4 | SIC/XE：指令格式 1–4、`nixbpe` 定址模式、PC/Base 相對定址 | SIC/XE / 功能模型 | **有效位址計算器**：位元欄位拆解 → EA 計算過程 |
| U5 | 從 CISC 到 RISC：RV32I、Load/Store 架構、為什麼 RISC 好管線化 | RV32I / 功能模型 | **同一程式 SIC vs RISC-V 並排對照**（指令數、記憶體存取次數） |
| U6 | 管線化：單週期 vs 多週期 vs 5 級管線、資料危障、Forwarding、Stall、CPI | RV32I（主）、SIC（對照）/ 管線 | **資料路徑動畫**、管線時序圖（cycle × stage 格子圖）、Forwarding 線 |
| U7 | 控制危障與分支預測：靜態預測、1-bit/2-bit 計數器、BTB、誤判代價 | RV32I / 管線 + 預測器 | 預測器狀態機動畫、誤判時 flush 的泡泡 |
| U8 | 記憶體階層：直接對映/集合關聯 Cache、替換策略、區域性、AMAT | 任一 ISA / Cache 模型 | **Cache 格子圖**（set × way、tag、valid、LRU）、命中率圖表 |
| U9 | 現代 CPU 前沿（進階選修）：超純量、亂序執行（Tomasulo/ROB）、推測執行與 Spectre 概念、RISC-V 擴充（M/C/V） | RV32I / OoO 模型 | 保留站、ROB 表格動畫、推測路徑視覺化 |

> **教學亮點：** U6 會讓學生親手把 SIC 放進 5 級管線，發現「記憶體運算元 + 累加器」的設計導致嚴重的結構與資料危障，再對照 RISC-V 的乾淨管線。這可以直接回答「為什麼現代 CPU 都走 Load/Store 設計」。

---

## 3. 使用者體驗設計

### 3.1 主畫面版面（課程模式）

```
┌───────────────────────────────────────────────────────────────────────────┐
│ ☰ U2-4 用 TIX 寫迴圈        [SIC ▾] [功能模型 ▾]        進度 ●●●○○  中/EN │
├──────────────────┬────────────────────────────────┬───────────────────────┤
│ 📖 課程說明       │ ✏️ 組合語言編輯器               │ 🔢 暫存器             │
│                  │  1 SUM   START 1000            │  A  000037  (55)  ▲  │
│ TIX 會把 X 加 1， │  2       LDX   ZERO            │  X  00000A  (10)     │
│ 再和運算元比較…   │▶ 3 LOOP  ADD   TABLE,X         │  L  000000           │
│                  │  4       TIX   COUNT           │  PC 001009  ◀        │
│ ❓ 預測：執行下一  │  5       JLT   LOOP            │  SW CC: '<'          │
│ 步後 X 是多少？   │  …                             ├───────────────────────┤
│ [ 輸入答案 ]     │                                │ 🧠 記憶體             │
│                  │  ⚠ 第 4 行：COUNT 未定義        │ 1000: 00 10 1B ...   │
│ 💡 提示 (1/3)    ├────────────────────────────────┤ 1003: 18 90 2A ...   │
│                  │ ⏮ ◀ ▶ ⏭  ⏯  速度 ━━●━━  週期 42 │ (高亮剛寫入的位元組)   │
│ [✔ 檢查答案]     │ 🧾 主控台 / 組譯輸出 / 目的碼    │                       │
└──────────────────┴────────────────────────────────┴───────────────────────┘
```

- 面板可停靠、可收合；每個關卡在設定中指定要顯示哪些面板，避免初學者資訊過載（漸進揭露）。
- 執行控制：**單步、倒退一步（time travel）**、執行到斷點、連續執行（可調速度）、重設。
- 數值顯示可切換 Hex / Dec / Bin / 字元；滑鼠移到指令上會顯示指令格式的位元欄位拆解。

### 3.2 進階視覺化面板（依單元解鎖）

| 面板 | 內容 | 首次出現 |
|---|---|---|
| 資料路徑圖 Datapath | SVG 方塊圖（PC、IR、ALU、MUX、暫存器檔、記憶體），當前週期的訊號線發亮，數值浮在線上 | U1（簡化版）、U6（完整管線版） |
| 組譯器過程 | Pass 1 / Pass 2 逐行播放，SYMTAB 與目的碼即時長出 | U3 |
| EA 計算器 | 指令位元 → n i x b p e → 計算式 → 有效位址 | U4 |
| 管線時序圖 | 橫軸週期、縱軸指令；標示 stall、bubble、flush、forwarding 來源 | U6 |
| 分支預測器 | 預測表 + 2-bit 狀態機動畫 + 準確率 | U7 |
| Cache 檢視 | set × way 表格，命中綠/失誤紅，統計 AMAT | U8 |
| 效能儀表 | 指令數、週期數、CPI、命中率、預測準確率 | U6 起 |
| 對照模式 | 兩個 ISA 或兩個微架構並排執行同一演算法 | U5、U6 |

### 3.3 教學互動模式：預測 → 觀察 → 解釋（POE）

每個關卡由「步驟」組成，步驟類型：

1. **閱讀**：Markdown 說明，可內嵌可互動的小元件（例如可點的指令位元欄位）。
2. **觀看**：自動播放範例程式，關鍵時刻暫停並標註。
3. **預測**：執行到某處前先問「下一步 A 會變成多少？」「這裡會不會 stall？」，學生作答後才揭曉。這是主動學習的核心。
4. **練習**：撰寫或修改程式，按「檢查」由引擎自動驗證。
5. **反思**：簡短選擇題或填空，確認觀念。

提示分 3 層（方向 → 具體 → 接近答案），錯誤訊息要具教學性（例如「你的迴圈少跑了一次，觀察最後一次 `TIX` 時的 CC」）。

### 3.4 自由模式（沙盒）

雖然主軸是課程，但沙盒幾乎零成本（就是不帶關卡的同一畫面），提供：任選 ISA × 微架構、範例程式庫、分享連結（程式碼編進 URL hash，不需後端）。

---

## 4. 系統架構

### 4.1 分層總覽

```
┌──────────────────────── 瀏覽器（主執行緒）────────────────────────┐
│  React UI：課程引擎 · 編輯器 · 視覺化面板 · i18n                     │
│        ▲ 狀態快照 / 事件批次              │ 指令（JSON）              │
└────────┼──────────────────────────────────┼─────────────────────────┘
         │      postMessage（版本化協定）     ▼
┌────────┴────────────── Web Worker ───────────────────────────────────┐
│  Bridge（TypeScript）── Pyodide ── Python 核心套件                    │
│                                    ├─ session（Facade / JSON API）    │
│                                    ├─ microarch（時序模型，可插拔）    │
│                                    ├─ isa（語意 + 工具鏈，可插拔）     │
│                                    ├─ memory（RAM / Cache 階層）      │
│                                    ├─ devices（I/O）                   │
│                                    └─ trace（事件、快照、倒退）        │
└──────────────────────────────────────────────────────────────────────┘
```

模擬器跑在 Web Worker，UI 不會因為連續執行而卡住；主執行緒只負責繪圖。

### 4.2 核心抽象（Python）

#### (a) ISA 外掛介面

```python
class ISA(Protocol):
    id: str                                   # "sic" | "sicxe" | "rv32i"
    def create_state(self) -> MachineState: ...  # 暫存器檔 + 記憶體 + 裝置
    def decode(self, state: MachineState, pc: int) -> DecodedInst: ...
    def take_trap(self, state: MachineState, trap: Trap) -> None: ...
    def execute(self, state: MachineState, inst: DecodedInst) -> None: ...  # 含 PC 更新，可丟出 Trap
    def disassemble(self, inst: DecodedInst) -> str: ...
    def describe(self) -> ISADescriptor: ...  # 暫存器清單、指令格式、給 UI 的中繼資料

@dataclass(frozen=True)
class DecodedInst:
    pc: int
    length: int                  # 位元組數（SIC 3；XE 1–4；RV32I 4）
    mnemonic: str
    fields: dict[str, int]       # 供 UI 拆解位元欄位：opcode, x, n, i, rd, rs1 …
    op_class: OpClass            # ALU / LOAD / STORE / BRANCH / JUMP / SYS / FP
    src_regs: tuple[str, ...]    # 讀取的暫存器 → 管線模型用來偵測資料危障
    dst_regs: tuple[str, ...]
    mem_read: bool
    mem_write: bool
```

`src_regs`／`dst_regs`／`op_class` 是讓微架構保持 **ISA 無關** 的關鍵：管線模型只看這些欄位就能判斷危障，不需要知道是 SIC 還是 RISC-V。

#### (b) 微架構外掛介面

```python
class Microarch(Protocol):
    id: str                                   # "functional" | "multicycle" | "pipe5" | "ooo"
    def tick(self) -> CycleReport: ...        # 前進一個時脈週期
    def step_instruction(self) -> None: ...   # 前進到下一條指令退休
    def describe(self) -> MicroarchDescriptor: ...  # 階段名稱、對應的資料路徑圖 id
```

**採用「功能優先、時序導向」（functional-first, timing-directed）模型：**

- ISA 的 `execute()` 是唯一的正確性來源（golden reference），依程式順序執行。
- 管線/亂序模型負責排程：計算每條指令在每個週期位於哪個階段、何時因危障 stall、何時 forwarding、分支誤判時哪些錯誤路徑指令被 flush。錯誤路徑指令只解碼、不執行。
- **優點**：指令語意只寫一次；新增 ISA 立即可用所有微架構；正確性好測（功能模型與管線模型的最終架構狀態必須完全相同，可做差分測試）。
- **代價**：不是真正的 RTL 模擬。管線暫存器內的數值由事件重建，對教學已經足夠，這是 gem5、Ripes、MARS 一類教學/研究模擬器常見的取捨。

#### (c) 事件與追蹤（Trace）

```python
# 狀態元件（記憶體、暫存器檔、裝置）本身可被觀察：只要在 step 期間被修改就自動產生事件，指令語意無法繞過
RegWrite(reg, old, new)      MemRead(addr, size, value)    MemWrite(addr, size, old, new)
Fetch(pc, raw)               Decode(inst)                  StageOccupancy(cycle, {stage: inst_id})
Stall(stage, reason, by)     Forward(src_stage, dst_stage, reg)   Flush(inst_ids, reason)
BranchPredict(pc, predicted, actual)                       CacheAccess(level, addr, set, way, hit, evicted)
DeviceIO(dev, dir, byte)     Interrupt(code)               Retire(inst_id)
```

- **倒退執行**：每個事件記錄 `old` 值，反向套用即可回到上一步；每 N 週期存一份完整快照，長距離跳轉時從快照重播。
- **UI 動畫**：前端只需訂閱事件批次，不必比對整個狀態。
- **課程檢查**：檢查器可以查詢事件流（例如「是否用到 `TIX`」「是否發生 load-use stall」）。

#### (d) 記憶體階層

`MemoryPort` 介面可串接：`CPU → [L1 I/D Cache] → [L2] → RAM`。Cache 參數（大小、區塊、關聯度、替換策略、寫入策略）由課程或使用者設定。功能模型下 Cache 只影響統計與時序，不影響正確性。

#### (e) Session Facade 與 JSON API

```python
session = Session(isa="sic", microarch="functional", cache=None)
session.assemble(source) -> AssembleResult   # 目的碼、SYMTAB、listing、錯誤（含行號）
session.load(object_code)
session.step(n=1) / session.tick(n=1) / session.run(until="halt"|"breakpoint", max_cycles=…)
session.undo(n=1)
session.state() -> dict        # 完整快照（記憶體以 bytes 傳遞）
session.drain_events() -> list[dict]
```

前端只透過這個 API 與核心互動；API 有版本號，並以契約測試鎖定格式。

### 4.3 前端技術選型

| 用途 | 選擇 | 理由 |
|---|---|---|
| 建置 | Vite + TypeScript | 快、靜態輸出 |
| UI | React + Zustand | 生態成熟、狀態簡單 |
| 編輯器 | CodeMirror 6 | 比 Monaco 輕量很多；自訂 SIC / RISC-V 語法高亮、錯誤標記、斷點欄 |
| 圖形 | SVG + React（資料路徑、管線圖）；Canvas（大量記憶體格） | SVG 好做互動與高亮 |
| Python | Pyodide（Web Worker 內） | 沿用 Python 核心與測試 |
| i18n | i18next；課程內容依語系分檔 | 中英切換 |
| 離線 | Service Worker（vite-plugin-pwa）快取 Pyodide | 教室網路不穩也能用；首次載入後秒開 |
| 進度儲存 | localStorage / IndexedDB（本機） | 不需後端 |

### 4.4 資料路徑圖：宣告式描述

每個微架構附一份 `datapath.json`，描述元件（位置、類型、標籤）與連線（id、路徑點），並宣告「哪個事件點亮哪條線」：

```json
{
  "components": [{"id": "alu", "type": "alu", "x": 420, "y": 200, "label": "ALU"}],
  "wires": [{"id": "rs1_to_alu", "points": [[300,180],[420,180]]}],
  "bindings": [{"event": "Forward", "when": {"dst_stage": "EX"}, "highlight": ["fwd_mem_ex"]}]
}
```

新增一種微架構時只需新增描述檔，不必改前端程式碼。

---

## 5. 課程引擎

### 5.1 關卡檔案格式

```
content/lessons/u2-sic-asm/04-tix-loop/
  lesson.yaml          # 中繼資料、步驟、檢查規則
  zh-TW.md             # 各步驟的說明文字（以標題分段）
  en.md
  starter.asm          # 起始程式
  solution.asm         # 參考解答（CI 用，不給學生看）
```

```yaml
id: u2-04-tix-loop
title: { zh-TW: 用 TIX 寫迴圈, en: Loops with TIX }
isa: sic
microarch: functional
panels: [lesson, editor, registers, memory, console]
steps:
  - type: read
    section: intro
  - type: watch
    program: example.asm
    pause_at: [{ line: 4, note: tix_explain }]
  - type: predict
    before_line: 5
    question: { zh-TW: "執行 TIX 之後 X 是多少？" }
    answer: { register: X }            # 由模擬器實際結果判分
  - type: exercise
    starter: starter.asm
    checks:
      - { type: assembles }
      - { type: halts, max_steps: 2000 }
      - { type: memory_word, symbol: TOTAL, equals: 55 }
      - { type: uses_mnemonic, mnemonic: TIX }
      - { type: max_instructions_executed, value: 60, hint: too_slow }
    hints: [hint1, hint2, hint3]
```

- 檢查器是可擴充的外掛（Python 端實作，以 `type` 註冊），例如 `register_equals`、`memory_range`、`output_equals`（I/O 裝置輸出）、`event_occurred`（例如「至少一次 forwarding」）、`cpi_below`。
- 測試資料可以參數化（隨機陣列），避免學生寫死答案。

### 5.2 進度與回饋

- 本機儲存：完成的關卡、預測答對率、提示使用次數。
- 單元完成時顯示概念總結卡。
- 匯出/匯入進度檔（JSON），方便換電腦或交給老師。

---

## 6. 專案結構（目標）

```
SIC-TDD/
├─ core/                        # Python 套件（名稱待定，暫稱 cpusim）
│  ├─ pyproject.toml
│  ├─ src/cpusim/
│  │  ├─ common/                # 位元運算工具、事件、trace、snapshot
│  │  ├─ memory/                # ram.py、cache.py、hierarchy.py
│  │  ├─ devices/               # ← 現有 devices.py
│  │  ├─ isa/
│  │  │  ├─ base.py
│  │  │  ├─ sic/                # ← 現有 registers / instruction / cpu 語意 / assembler / loader
│  │  │  ├─ sicxe/
│  │  │  └─ rv32i/
│  │  ├─ microarch/
│  │  │  ├─ base.py
│  │  │  ├─ functional.py       # ← 現有 CPU.step 的執行循環
│  │  │  ├─ multicycle.py
│  │  │  ├─ pipe5.py
│  │  │  ├─ predictors/
│  │  │  └─ ooo/                # 進階
│  │  ├─ lessons/checkers.py
│  │  └─ session.py             # Facade + JSON API
│  └─ tests/                    # ← 現有測試遷移至此，結構對應 src
├─ web/
│  ├─ src/
│  │  ├─ worker/                # Pyodide bridge
│  │  ├─ panels/                # Editor、Registers、Memory、Datapath、Pipeline、Cache、Console、Lesson
│  │  ├─ lesson-engine/
│  │  ├─ i18n/
│  │  └─ app/
│  └─ tests/                    # vitest + Playwright
├─ content/
│  ├─ lessons/
│  ├─ examples/
│  └─ datapaths/
├─ docs/
└─ .github/workflows/           # CI：pytest、ruff、vitest、playwright、課程解答驗證、部署 Pages
```

### 6.1 現有程式碼的去向

| 現有檔案 | 新位置 / 處理 |
|---|---|
| `memory.py` | `memory/ram.py`，實作 `MemoryPort`；大小改成參數（SIC 32KB、XE 1MB、RV32I 可設定） |
| `registers.py` | `isa/sic/registers.py`；改成由 `ISADescriptor` 描述的通用暫存器檔 |
| `instruction.py` | `isa/sic/decoder.py`，輸出 `DecodedInst` |
| `cpu.py` | 拆開：指令語意 → `isa/sic/semantics.py`；執行循環 → `microarch/functional.py`；中斷/保護 → `isa/sic/system.py` |
| `loader.py` | `isa/sic/loader.py`（XE 共用） |
| `devices.py` | `devices/` |
| `assembler/*` | `isa/sic/assembler/`，補上 Pass 2 |
| `machine.py` | 由 `session.py` 取代 |
| `tests/*` | 全部保留並遷移；**重構期間測試必須持續全綠** |

---

## 7. 測試與品質策略

| 層級 | 方法 |
|---|---|
| ISA 語意 | pytest 單元測試（延續 TDD）；RV32I 以官方 `riscv-tests` 子集作為黃金測試 |
| 微架構 | **差分測試**：同一程式在 functional 與 pipe5/ooo 下跑完，架構狀態必須完全一致；另有時序測試（某程式應出現 N 次 stall、CPI = x） |
| 組譯器 | 以課本範例程式（如 Beck Fig. 2.1 COPY）比對目的碼，逐位元組相同 |
| 倒退執行 | 屬性測試：任意執行 k 步再 undo k 步，狀態等於初始 |
| API 契約 | JSON schema 驗證；前後端共用 schema 產生 TS 型別 |
| 課程內容 | CI 對每個關卡執行 `solution.asm`，必須通過全部檢查；`starter.asm` 必須「不」通過 |
| 前端 | vitest（元件、課程引擎）；Playwright 端對端（載入 → 組譯 → 單步 → 檢查） |
| 效能預算 | 功能模型 ≥ 10⁵ 指令/秒（Pyodide 內）；首次載入 < 15 MB；之後離線秒開 |

---

## 8. 實作路線圖

每個階段都有可展示的成果與完成標準（Exit criteria）。

### Phase 0 — 地基整理（核心重構）
- 修正目前失敗的 `test_instruction_word_out_of_bounds`
- 建立 `core/` 套件、`pyproject.toml`、ruff、GitHub Actions CI
- 定義 `ISA`／`Microarch`／可觀察狀態與事件模型；把現有 SIC 程式碼遷移到新架構
- 實作 trace 與 undo
- **完成標準**：所有既有測試遷移後全綠；`Session` 可以載入程式、單步、倒退

### Phase 1 — SIC 完整化
- 補齊指令：`LDX STX LDL STL LDCH STCH JSUB RSUB TIX JLT JGT MUL DIV AND OR`
- 組譯器 Pass 2：目的碼、H/T/E/M 紀錄、錯誤訊息含行號；產出 listing 與 SYMTAB 給 UI
- 組譯器輸出「過程事件」（逐行 LOCCTR、SYMTAB 新增），供 U3 動畫使用
- **完成標準**：Beck 課本 COPY 程式組譯結果逐位元組正確，並可在模擬器跑完、透過裝置輸出正確

### Phase 2 — Web MVP
- Vite + React 專案、Pyodide Worker bridge、JSON API
- 面板：編輯器（語法高亮、錯誤標記、斷點）、暫存器、記憶體、主控台、執行控制（含倒退）
- 部署到 GitHub Pages、PWA 離線快取
- **完成標準**：在瀏覽器寫 SIC 程式 → 組譯 → 單步/倒退 → 看到暫存器與記憶體變化

### Phase 3 — 課程引擎 + U1/U2
- 關卡格式解析、步驟播放器、預測題、檢查器框架、提示系統、本機進度
- i18n 架構（先完成中文，英文留骨架）
- 撰寫 U1、U2 共約 10 關
- **完成標準**：一位沒看過的同學能獨立完成 U1–U2；CI 驗證所有解答

### Phase 4 — 系統軟體視覺化（U3）+ 簡化資料路徑圖
- 組譯過程動畫面板、Loader/重定位視覺化
- 宣告式資料路徑渲染器 + SIC 功能模型的簡化資料路徑圖
- **完成標準**：U3 關卡上線；資料路徑會隨單步發亮

### Phase 5 — SIC/XE（U4）
- 指令格式 1–4、`nixbpe` 定址、B/S/T 暫存器、1MB 記憶體、浮點（可延後）
- 組譯器支援 XE（`+`、`#`、`@`、`BASE`）
- EA 計算器面板
- **完成標準**：課本 XE 版 COPY 程式正確組譯與執行；U4 上線

### Phase 6 — RISC-V RV32I（U5）
- RV32I 語意、解碼、組譯器（含常用 pseudo-instructions）、ecall 簡易 I/O
- 對照模式（並排執行）
- **完成標準**：通過 `riscv-tests` rv32ui 子集；U5 上線

### Phase 7 — 管線化（U6、U7）
- 多週期模型、5 級管線模型（危障偵測、forwarding、stall、flush）
- 分支預測器外掛：static、1-bit、2-bit、BTB
- 管線時序圖、完整管線資料路徑圖、預測器面板、效能儀表
- 讓 SIC 也能在管線上跑（教學對照用）
- **完成標準**：差分測試全綠；U6、U7 上線

### Phase 8 — 記憶體階層（U8）
- 可設定的 L1/L2 Cache、替換與寫入策略、AMAT 統計
- Cache 面板
- **完成標準**：經典的矩陣走訪（列優先 vs 行優先）實驗可重現命中率差異；U8 上線

### Phase 9 — 現代 CPU 前沿（U9，進階）
- 超純量（雙發射）、Tomasulo + ROB 亂序模型、推測執行與 Spectre 概念示範
- RISC-V M/C 擴充；V 擴充以概念性介紹為主
- **完成標準**：OoO 模型通過差分測試；U9 上線

```
P0 ─▶ P1 ─▶ P2 ─▶ P3 ─▶ P4 ─▶ P5 ─▶ P6 ─▶ P7 ─▶ P8 ─▶ P9
核心   SIC    Web    課程    系統    SIC/XE  RV32I  管線    Cache  OoO
重構   完整   MVP    引擎    軟體                   預測
          └── 第一個可給學生用的版本（P3 結束）──┘
```

> P1 和 P2 互不依賴，可以並行；P3 結束就是第一個可以給學生試用的版本（MVP）。

---

## 9. 風險與對策

| 風險 | 影響 | 對策 |
|---|---|---|
| Pyodide 首次下載約 10 MB | 首次開啟慢 | 載入畫面顯示進度 + Service Worker 快取；只載入需要的 Pyodide 模組（不載 numpy 等） |
| Python 在 Wasm 中較慢 | 長程式連續執行慢 | 事件批次化、可關閉細節追蹤的「快速模式」；熱點必要時最佳化；教學程式規模小，影響有限 |
| 功能優先模型不是真 RTL | 部分進階學生想看真實管線暫存器值 | 文件中誠實說明；由事件重建管線暫存器的顯示值 |
| 範圍過大 | 永遠做不完 | 嚴格依階段交付；P3 即 MVP；P9 為選修 |
| 教材品質 | 軟體好但不好學 | 每單元找學生試用，以預測題答對率與提示使用率找出卡關點 |
| 前後端協定漂移 | 難以除錯 | 共用 JSON schema + 契約測試 |

---

## 10. 待決事項

1. **專案/套件名稱**：專案已不只有 SIC，是否改名（例如 `cpusim`、`CPU Lab`）？repo 名稱要不要跟著改？
2. **Repo 組織**：建議 monorepo（`core/` + `web/` + `content/`），是否同意？
3. **授權**：程式碼（建議 MIT）與課程內容（建議 CC BY-SA 4.0）。
4. **課本對齊**：關卡是否對應 Beck 課本章節編號，以及 RISC-V 部分是否對齊 Patterson & Hennessy《Computer Organization and Design RISC-V Edition》？
5. **SIC/XE 浮點**：48-bit 浮點格式是否要在 P5 完整實作，還是延後？
