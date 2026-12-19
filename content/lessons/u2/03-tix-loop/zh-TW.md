## TIX：迴圈的好幫手 {#intro}

`TIX m`（Test and Increment indeX）一次做兩件事：

1. X ← X + 1
2. 比較 X 與記憶體字組 m，設定 CC（像 `COMP` 一樣）

搭配 `JLT` 就是一個「重複 m 次」的迴圈：

```
         LDX     ZERO
LOOP     ...               迴圈本體
         TIX     COUNT
         JLT     LOOP
```

注意：**只有比較類指令（COMP、TIX、TD）會改變 CC**，`LDA`、`ADD`、`STA` 不會，所以可以把它們放在 `TIX` 和 `JLT` 中間。

## 看迴圈繞幾圈 {#watch}

這個程式讓 X 從 0 數到 3。單步執行，數數看 `TIX` 被執行了幾次，並注意每次的 X 和 CC。

## TIX 做了什麼 {#note-tix}

執行 `TIX THREE` 時，X 先加 1，再與 3 比較。X = 1、2 時 CC = `<`，X = 3 時 CC = `=`。

## JLT 決定要不要回頭 {#note-jlt}

CC 是 `<` 就跳回 `LOOP`；X 到 3 時 CC 變成 `=`，迴圈結束。

## 預測：第一次 TIX 之後 {#predict-x}

程式停在第一次執行 `TIX THREE` 之前，X = 0。執行它之後 X 是多少？

## 說明 {#predict-x-explain}

TIX 先把 X 加 1，所以 X = **1**，接著與 3 比較得到 CC = `<`。

## 練習：1 + 2 + … + N {#task}

計算 **TOTAL = 1 + 2 + … + N**（N ≥ 1）。檢查器會測試 N = 10、1、100。

## 提示 1 {#hint-1}

讓 X 依序變成 1、2、…、N：每圈先 `TIX N`，這時 X 就是這一圈要加的數。

## 提示 2 {#hint-2}

`ADD` 只能加記憶體中的值，不能直接加 X。先用 `STX TEMP` 把 X 存到記憶體，再 `ADD TEMP`。

## 提示 3 {#hint-3}

`STX` 和 `ADD` 不改變 CC，所以順序可以是：`TIX N` → `STX TEMP` → `ADD TEMP` → `JLT LOOP`。
