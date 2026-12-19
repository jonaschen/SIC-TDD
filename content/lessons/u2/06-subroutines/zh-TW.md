## 呼叫與返回 {#intro}

**副程式**是一段可以重複使用的程式。SIC 用兩條指令完成呼叫與返回：

| 指令 | 動作 |
|---|---|
| `JSUB m` | L ← PC（下一條指令的位址），然後跳到 m |
| `RSUB` | PC ← L，回到呼叫者 |

所以 **L（Linkage register）** 記住「做完要回到哪裡」。在 Beck 課本的 COPY 程式中，`JSUB RDREC` 與 `JSUB WRREC` 就是這樣呼叫讀寫副程式的。

## 預測：L 會是多少？ {#predict-l}

程式停在 `JSUB SUB`（位址 `1000`）。執行後 L 是多少（十六進位）？

## 說明 {#predict-l-explain}

JSUB 執行時，PC 已經指向下一條指令 `1003`，JSUB 把它存進 L，所以 L = **`1003`**，PC 則跳到 SUB。

## 看 RSUB 回家 {#watch}

繼續單步，注意 `RSUB` 如何讓 PC 回到 `1003`。

## RSUB {#note-rsub}

RSUB 把 L 複製到 PC。下一步就會回到主程式的 `J *`。

## 巢狀呼叫 {#quiz-nested}

如果副程式 A 裡面又用 `JSUB` 呼叫副程式 B，L 會被覆蓋，A 就回不去了。該怎麼辦？

## 說明 {#quiz-nested-explain}

SIC 只有一個 L 暫存器。要做巢狀呼叫，就得在呼叫前用 `STL` 把 L 存到記憶體，返回前再用 `LDL` 載回。COPY 程式一開頭的 `STL RETADR` 就是在做這件事。

## 練習：寫一個副程式 {#task}

主程式已經寫好，它呼叫兩次副程式 `TRIPLE`。請完成 `TRIPLE`，讓它把 **A 變成 3 × A** 再返回。

## 提示 1 {#hint-1}

只要在 `RSUB` 之前加上一條 `MUL THREE`。

## 提示 2 {#hint-2}

副程式的第一條指令要帶著 `TRIPLE` 標籤，因為 `JSUB TRIPLE` 會跳到那裡。
