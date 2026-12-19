## 索引定址 {#intro}

在運算元後面加上 `,X` 就是**索引定址**：CPU 會把 X 加到位址上，得到真正存取的**有效位址**（effective address）：

```
LDA  TABLE,X        有效位址 = TABLE + X
```

在機器碼中，這是指令的 `x` 位元（第 15 位元）。所以在組譯清單中，索引定址指令的目的碼第 3 個十六進位數字會加 8，例如 `LDA` 位址 `100F` 的 `00100F` 變成 `00900F`。

**陣列的位移要以位元組計算**：每個字組佔 3 個位元組，所以第 0、1、2 個元素的位移分別是 0、3、6。

## 預測：讀到哪一個元素？ {#predict-index}

X 已經是 6，程式停在 `LDA TABLE,X`。執行後 A 是多少（十進位）？

## 說明 {#predict-index-explain}

有效位址 = TABLE + 6，也就是第 3 個字組（位移 0、3、**6**），所以 A = **300**。

## 練習：陣列總和 {#task}

計算 `TABLE` 中 5 個字組的總和，存到 `TOTAL`。檢查器會換掉陣列內容再測試。

這是 Beck 課本中 SIC 處理陣列的典型寫法：用記憶體中的 `INDEX` 記住位移，每圈加 3。

## 提示 1 {#hint-1}

迴圈本體：`LDX INDEX` → `LDA TOTAL` → `ADD TABLE,X` → `STA TOTAL`。

## 提示 2 {#hint-2}

每圈把 INDEX 加 3（`LDA INDEX`、`ADD THREE`、`STA INDEX`），再 `COMP K15`、`JLT LOOP`。
