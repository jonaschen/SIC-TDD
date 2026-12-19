# 課程內容 / Course content

課程是資料，不是程式碼：新增或修改一課不需要改任何 TypeScript 或 Python。

```
content/lessons/
  units.toml                 單元列表（id、順序、雙語標題與簡介）
  u1/01-memory/
    lesson.toml              這一課的步驟
    zh-TW.md                 文字（必要）
    en.md                    英文文字（選用，缺少時顯示中文）
    example.asm              步驟用到的程式
```

## lesson.toml

```toml
id = "u1-01-memory"          # 全課程唯一
order = 1                    # 單元內的順序
title = { "zh-TW" = "…", en = "…" }
summary = { "zh-TW" = "…", en = "…" }
program = "example.asm"      # watch / predict 步驟的預設程式（可在步驟中用 program 覆寫）
panels = ["registers", "memory"]   # 右側面板：registers / memory / console / assembler

[[steps]]
type = "read"                # 純文字
section = "intro"            # 對應 Markdown 的 {#intro}
```

| type | 欄位 |
|---|---|
| `read` | `section`、`program`（選用：讓右側面板顯示這個程式） |
| `watch` | `section`、`notes = [{ line = 3, section = "…" }]`（PC 停在該行時顯示） |
| `predict` | `section`、`stop_at_line`（先執行到這一行）、`answer`、`explain` |
| `quiz` | `section`、`choices = [{ "zh-TW" = "…", en = "…" }, …]`、`answer`（從 0 起算）、`explain`、`program`（選用） |
| `exercise` | `section`、`starter`、`solution`、`hints = ["…"]`、`static`、`[[steps.runs]]` |
| `compare` | `section`、`programs = [{ isa = "sic", file = "a.asm", label = {…}, input = "…" }, …]`（在全新的機器上執行並量測，並排顯示） |

`predict` 的 `answer`：

- 執行類：`{ register = "PC", format = "hex" }`、`{ symbol = "COPY", format = "dec" }`（記憶體字組）、
  `{ cc = true }`（條件碼）。需要 `stop_at_line`；學生送出答案後，程式會執行**一條**指令再比對。
- 組譯類（不執行、不需要 `stop_at_line`）：`{ symbol_address = "BUFFER" }`、
  `{ object_code_line = 4 }`、`{ program_length = true }`（預設十六進位）。
- 整段執行類（管線與快取課程）：`{ stat = "cycles" }`，也可以是 `retired`、`stall_cycles`、`forwards`、
  `mispredicts`、`flushed`，以及 `cache_hits`、`cache_misses`、`cache_compulsory`、`cache_capacity`、
  `cache_conflict`、`cache_writebacks`。送出後程式會執行到結束，再比對微架構的統計數字。

`panels` 可用：`registers`、`memory`、`console`、`assembler`、`datapath`（資料路徑圖）、
`process`（組譯過程播放）、`loader`（載入器）、`ea`（有效位址／指令欄位）、`pipeline`（管線時序圖）、`cache`（資料快取）。

課程可以用 `isa = "sicxe"` 或 `isa = "rv32i"` 指定指令集（預設 `sic`）。RISC-V 的符號區分大小寫，
檢查與預測中的 `symbol` 要和程式中的標籤一致。

`microarch = "pipe5"` 讓課程在 5 級管線上執行，`microarch_options = { forwarding = true, predictor = "2bit" }`
設定選項（`predictor`：`not_taken`、`taken`、`1bit`、`2bit`）。任何一步都可以用自己的
`microarch_options` 覆蓋課程的設定（例如只在某一步關掉 forwarding）。兩種微架構都可以加資料快取：
`microarch_options = { cache = { size = 256, block = 16, ways = 1, policy = "lru", write_policy = "write-back", miss_penalty = 10 } }`
（`policy`：`lru`／`fifo`；`write_policy`：`write-back`／`write-through`；容量、區塊、路數都要是 2 的次方）。

### 練習的自動檢查

```toml
static = [{ type = "uses_mnemonic", mnemonic = "TIX" }]     # 或 not_uses_mnemonic
# 組譯結果：{ type = "symbol", symbol = "NAME", equals = 0x1042 }、
#          { type = "program_length", equals = 0x4D }、{ type = "relocatable" }

[[steps.runs]]                       # 每個 run 是一次全新的執行
load_address = 0x3000               # 選用：重定位後再執行（符號位址會跟著移動）
setup = [{ symbol = "N", word = 100 }]   # 也可用 offset、byte、text
input = "hello\\0"                   # 輸入裝置 F1 的內容（\0 = 位元組 00）
max_steps = 10000
checks = [
  { type = "halts" },
  { type = "memory_word", symbol = "TOTAL", equals = 5050 },
  # register / memory_bytes（text 或 hex）/ output / max_executed / max_cycles / max_cache_misses
]
```

`max_cycles` 需要在管線上執行：在該 run 加上 `microarch = "pipe5"`（以及 `microarch_options`）；
`max_cache_misses` 需要在該 run 的 `microarch_options` 設定 `cache`。

**一定要用不同的 setup 多測幾次**，避免學生把答案寫死。

## 資料路徑圖

`content/datapaths/<isa>-<microarch>.json`（例如 `sic-functional.json`）描述元件、連線，
以及「哪種指令點亮哪些線」的 `bindings`。條件可用 `retired`、`taken`、`indexed`、
`mem_read`、`mem_write`、`device`、`mnemonic`、`not_mnemonic`、`reg_write`、`writes_reg`（任何暫存器），
以及 SIC/XE 的 `pc_relative`、`base_relative`、`immediate`、`indirect`。
建置時會檢查每個 binding 引用的 id 都存在。

## Markdown

以 `## 標題 {#id}` 切成多個段落，`section`、`explain`、`hints`、`notes` 都引用這些 id。
標題可以留空：`## {#hint-1}`。

## 驗證

```bash
cd core && pytest tests/lessons
```

測試會檢查：所有引用的段落、檔案與行號都存在；程式都能組譯；
**參考解答通過自己的檢查，起始程式則不通過**。參考解答不會被打包進網頁。
