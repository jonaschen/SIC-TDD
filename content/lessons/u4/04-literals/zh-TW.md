## 讓組譯器幫忙 {#intro}

寫組合語言時，常常需要常數。到目前為止我們都得自己定義：`EOF BYTE C'EOF'`、`LDA EOF`。SIC/XE 組譯器（Beck §2.3）提供幾個省事的功能：

| 寫法 | 意思 |
|---|---|
| `LDA =C'EOF'` | **literal**：直接把常數寫在運算元裡，組譯器會替你產生它 |
| `LTORG` | 把目前累積的 literal 放在這裡（literal 池）；沒有 LTORG 就放在程式最後 |
| `MAXLEN EQU 4096` | 定義一個**符號常數**，不佔記憶體 |
| `BUFEND EQU *` | `*` 是目前的位址（LOCCTR） |
| `BUFEND-BUF` | **運算式**：兩個位址相減得到長度 |

和 `#4096` 不同，literal 是一個放在記憶體裡的常數，指令存取的是**它的位址**。

## 看組譯清單 {#watch}

打開**組譯結果**的「組譯清單」：`LTORG` 那一行後面多出一行 `*  =C'ABC'`，那就是 literal 池。`EQU` 那兩行不產生目的碼，也不佔位址，但會出現在符號表中。

## literal {#note-literal}

`=C'ABC'` 被放到 LTORG 的位置（`100D`），這條指令用 PC 相對定址去讀它。下一行用的是同一個 literal，所以池裡只有一份。

## EQU 常數 {#note-equ}

`MAXLEN` 是 BUFEND − BUF = 20（十六進位 `14`）。它是常數，不是位址，所以要寫 `#MAXLEN` 當立即值使用。

## 預測：LDA =C'ABC' 的目的碼 {#predict-code}

`LDA =C'ABC'` 在 `1000`，literal 池在 `100D`。這行的目的碼是什麼？（`LDA` 的運算碼是 `00`）

## 說明 {#predict-code-explain}

PC = `1003`，disp = `100D` − `1003` = `00A`。`00` + n i (`11`) = `03`；x b p e = `0010` = `2`：**`03200A`**。

## 預測：MAXLEN 的值 {#predict-maxlen}

符號表中 MAXLEN 的值是多少？（十六進位）

## 說明 {#predict-maxlen-explain}

BUF 在 `1010`，BUFEND 在 `1024`：`1024` − `1010` = **`14`**（20 個位元組）。

## 哪個運算式是合法的？ {#quiz-reloc}

BUF 和 BUFEND 都是位址（程式搬家時會跟著變）。下面哪一個運算式在可重定位的程式中有意義？

## 說明 {#quiz-reloc-explain}

程式搬到別處時，兩個位址都會加上同一個位移，**相減**後位移抵消，得到不會變的長度（絕對值）。**相加**的結果會加上兩次位移，載入器無法修正，組譯器會回報錯誤。

## 練習：用 EQU 和 literal {#task}

這個程式把 BUF 填滿 `'Z'`。請改寫它：

1. 用 `MAXLEN EQU BUFEND-BUF` 定義長度，`+LDT #MAXLEN` 不再寫死 20。
2. 用 literal `=C'Z'` 取代 `ZCHAR`，並刪掉 `ZCHAR BYTE C'Z'` 這行。

## 提示 1 {#hint-1}

`MAXLEN EQU BUFEND-BUF` 要寫在 `BUFEND EQU *` **之後**：EQU 用到的符號必須先定義。

## 提示 2 {#hint-2}

literal 會放在 `LTORG` 或程式最後。若放在最後，它會在 BUF 之後，這樣也沒問題。
