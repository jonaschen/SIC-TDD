## 12 位元怎麼夠用？ {#intro}

格式 3 只有 12 位元的 **disp**（位移），但 SIC/XE 的位址有 20 位元。另外三個位元決定 disp 怎麼變成目標位址 TA：

| 位元 | 算法 | disp 範圍 |
|---|---|---|
| **p** = 1 | **PC 相對**：TA = PC + disp | −2048 … 2047（有號數） |
| **b** = 1 | **基底相對**：TA = B + disp | 0 … 4095 |
| 都是 0 | 直接：TA = disp | 0 … 4095 |
| **e** = 1 | **格式 4**：20 位元位址，TA = address | 整個記憶體 |
| **x** = 1 | 再加上 X（索引） | |

注意：執行時 **PC 已經指向下一條指令**，所以 PC 相對要用「下一條指令的位址」來算。

組譯器的規則（Beck 的作法）：先試 PC 相對；放不下就試基底相對，但程式要先用 `BASE` 告訴組譯器 B 會是什麼值（`BASE` 本身不產生目的碼，B 要自己用 `LDB` 載入）；兩者都不行，就只能寫成格式 4（`+`）。

## 觀察 TA 的計算 {#watch}

單步執行，每一步看有效位址面板中的 **b p e** 位元和 TA 的算式。這個程式是可重定位的（START 0），想一想哪幾條指令會有 M 紀錄。

## PC 相對 {#note-pc}

`LDCH STR,X`：p = 1、x = 1，TA = disp + PC + X。

## 往回跳 {#note-back}

`JLT LOOP` 要往回跳，disp 是負數，以 12 位元二補數存放。

## 基底相對 {#note-base}

BUF 距離這裡超過 2047 個位元組，PC 相對放不下，所以用 b = 1：TA = B + disp + X。

## 格式 4 {#note-format4}

e = 1，指令有 4 個位元組，位址欄位直接放 20 位元的 TA。

## 預測：JLT LOOP 的目的碼 {#predict-jlt}

`JLT LOOP` 在位址 `000B`，LOOP 在 `0006`。它的目的碼是什麼？（`JLT` 的運算碼是 `38`）

## 說明 {#predict-jlt-explain}

PC = `000E`（下一條指令），disp = `0006` − `000E` = −8 = `FF8`（12 位元二補數）。第一個位元組 `38` + n i (`11`) = `3B`；x b p e = `0010` = `2`：**`3B2FF8`**。

## 預測：STCH BUF,X 的目的碼 {#predict-stch}

`STCH BUF,X` 在 `0012`，BUF 在 `0BD6`，B = BUF。目的碼是什麼？（`STCH` 是 `54`）

## 說明 {#predict-stch-explain}

PC 相對的 disp = `0BD6` − `0015` = `BC1` = 3009，超過 2047；改用基底相對：disp = `0BD6` − `0BD6` = 0。`54` + `3` = `57`；x b p e = `1100` = `C`：**`57C000`**，和課本 Fig. 2.6 的 `STCH BUFFER,X` 一樣。

## 誰需要 M 紀錄？ {#quiz-relocation}

這個程式的目的碼只有 `+LDB` 和 `+JSUB` 兩筆 M 紀錄。為什麼 PC 相對的 `LDCH STR,X` 不需要？

## 說明 {#quiz-relocation-explain}

PC 相對存的是「距離」：程式整個搬到別的位址，STR 和指令之間的距離不變，所以目的碼不必改。格式 4 存的是**絕對位址**，搬家後就要靠 M 紀錄修正。這也是 SIC/XE 程式的 M 紀錄比 SIC 少得多的原因。

## 練習：修正組譯錯誤 {#task}

這個程式組譯不過：`STA RESULT` 離 RESULT 超過 4000 個位元組。修正它，讓程式能組譯，並把 7 存進 RESULT。

## 提示 1 {#hint-1}

最簡單的方法：把它改成格式 4，`+STA RESULT`。

## 提示 2 {#hint-2}

另一種方法是基底相對：先 `LDB #RESULT`（這行也夠不著，要寫成 `+LDB`），再加一行 `BASE RESULT`。
