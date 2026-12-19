## 一台不一樣的 CPU {#intro}

SIC 是 1970 年代風格的教學機器：一個累加器 A，幾乎每條指令都直接存取記憶體。現代 CPU 走的是另一條路，**RISC**（精簡指令集）。我們用開放的 **RISC-V** 來看它：

- **32 個暫存器**，每個 32 位元：`x0`–`x31`，習慣用 ABI 名字：`zero`（永遠是 0）、`ra`（返回位址）、`sp`（堆疊指標）、`a0`–`a7`（參數）、`t0`–`t6`（暫存）、`s0`–`s11`（保存）。
- **三運算元**：`add a2, a0, a1` 是 a2 = a0 + a1，不用像 SIC 一直把東西搬進搬出累加器。
- **Load/Store 架構**：只有 `lw`（load word）和 `sw`（store word）這類指令會存取記憶體，運算指令只用暫存器。
- **每條指令固定 4 個位元組**，記憶體是**小端序**（little-endian）：一個字組的最低位元組放在最小的位址。

程式分成 `.text`（程式碼，從位址 0 開始）和 `.data`（資料，從 `2000` 開始）。標籤後面要加冒號，`#` 之後是註解。

## 單步觀察 {#watch}

單步執行，注意暫存器面板中哪些暫存器改變了，以及**有效位址**面板如何算出 lw / sw 的位址（rs1 + 立即值）。`la` 是**虛擬指令**，組譯器會把它換成兩條真正的指令（auipc + addi）。

## load {#note-lw}

`lw a0, 0(t0)`：記憶體位址 = t0 + 0。讀出的 4 個位元組放進 a0。

## 只用暫存器 {#note-add}

`add` 只讀 a0、a1，寫 a2，完全不碰記憶體。

## store {#note-sw}

`sw a2, 4(t0)`：把 a2 寫到位址 t0 + 4（也就是 y）。注意 store 的「目的地」寫在第二個運算元。

## x0 {#note-zero}

`zero`（x0）在硬體上就接到 0。寫進去的值會被丟掉，所以它可以當「我不需要結果」的目的地。

## 預測：add 之後 {#predict-add}

程式停在 `add a2, a0, a1`。執行後 a2 是多少（十進位）？

## 說明 {#predict-add-explain}

a0 = x = 5，a1 = y = 7，所以 a2 = **12**。

## 預測：寫到 zero {#predict-zero}

程式停在 `addi zero, a2, 1`。執行後 zero 是多少（十進位）？

## 說明 {#predict-zero-explain}

**0**。x0 永遠是 0，這是 RISC-V 很省事的設計：`mv a0, a1` 其實就是 `addi a0, a1, 0`，`nop` 是 `addi zero, zero, 0`。

## 誰會存取資料記憶體？ {#quiz-memory}

在這個程式中（不算取指令），哪些指令會讀寫資料記憶體？

## 說明 {#quiz-memory-explain}

**只有 lw 和 sw**。這就是 load/store 架構：要運算的資料先 load 進暫存器，算完再 store 回去。比較 SIC 的 `ADD ALPHA`：一條指令裡既讀記憶體又做運算。

## 練習：三個數相加 {#task}

用 RISC-V 做 U1 做過的事：**total = alpha + beta + gamma**。t0 已經指向 alpha，四個字組依序相鄰，每個 4 個位元組。

## 提示 1 {#hint-1}

beta 在 `4(t0)`、gamma 在 `8(t0)`、total 在 `12(t0)`。

## 提示 2 {#hint-2}

用三個 `lw` 讀到 t1、t2、t3，兩個 `add` 相加，最後 `sw t1, 12(t0)`。
