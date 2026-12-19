## 組譯器在做什麼？ {#intro}

**組譯器**（assembler）把組合語言翻譯成機器能執行的**目的碼**（object code）。SIC 的組譯器分成兩遍（two-pass）：

1. **Pass 1**：決定每一行的**位址**，並把所有標籤記到**符號表 SYMTAB**。
2. **Pass 2**：查表產生每一行的目的碼，寫成**目的程式**（object program）。

Pass 1 用一個計數器 **LOCCTR**（location counter）：從 `START` 的位址開始，每讀一行就加上這一行佔用的位元組數：

| 敘述 | 佔用 |
|---|---|
| 一般指令 | 3 位元組 |
| `WORD` | 3 位元組 |
| `RESW n` | 3 × n 位元組 |
| `RESB n` | n 位元組 |
| `BYTE C'…'` | 字元數 |
| `BYTE X'…'` | 十六進位數字數 ÷ 2 |

注意：`RESW`、`RESB` 的 n 是**十進位**，位址則都是**十六進位**。

## 播放 Pass 1 {#replay}

右邊的**組譯過程**面板可以一行一行重播組譯器的工作。按 **▶** 前進，觀察：

- **LOCCTR** 怎麼隨著每一行增加（`→` 後面是下一行的位址）。
- 遇到有標籤的行，**SYMTAB** 多了一筆（以黃色標示）。
- 第 2 行就用到了 `ALPHA`，但它要到第 6 行才被定義。

## 預測：BUFFER 的位址 {#predict-buffer}

不要用面板，自己算算看：Pass 1 結束時，SYMTAB 裡 **BUFFER** 的位址是多少？（十六進位）

## 說明 {#predict-buffer-explain}

4 條指令 + 2 個 `WORD` 共 6 × 3 = 18 = `12`（十六進位）位元組，所以 MSG 在 `2012`；`C'HELLO'` 佔 5 個位元組，GAMMA 在 `2017`；`RESW 1` 佔 3 個位元組，所以 BUFFER 在 **`201A`**。

## 預測：程式長度 {#predict-length}

程式的長度（最後的 LOCCTR 減去起始位址）是多少個位元組？（十六進位）

## 說明 {#predict-length-explain}

BUFFER 佔 10（十進位）= `A` 個位元組，LAST 在 `2024`，`X'FF'` 佔 1 個位元組，最後 LOCCTR = `2025`。長度 = `2025` − `2000` = **`25`**。這個數字會寫進目的程式的 H 紀錄。

## 為什麼要兩遍？ {#quiz-two-passes}

為什麼組譯器不在讀到每一行的時候，就直接產生目的碼？

## 說明 {#quiz-two-passes-explain}

這叫做**前向參考**（forward reference）：第 2 行的 `LDA ALPHA` 需要 ALPHA 的位址，但組譯器要讀到第 6 行才知道。所以先用 Pass 1 把所有位址算好放進 SYMTAB，Pass 2 才能把每個符號換成位址。

## 練習：保留記憶體 {#task}

修改 `TABLE` 和 `NAME` 兩行，讓 **TABLE 保留 20 個字組**、**NAME 保留 8 個位元組**。

檢查器會確認 SYMTAB 中 NAME 和 LAST 的位址，以及程式長度是否正確。可以在組譯過程面板中驗證你的想法。

## 提示 1 {#hint-1}

`RESW` 和 `RESB` 的運算元是**十進位**的個數：`RESW 20`、`RESB 8`。

## 提示 2 {#hint-2}

TABLE 在 `1006`，20 個字組 = 60 = `3C` 個位元組，所以 NAME 在 `1006` + `3C` = `1042`。
