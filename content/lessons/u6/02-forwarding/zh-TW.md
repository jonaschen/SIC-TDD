## 結果還沒寫回 {#intro}

`addi a0, zero, 5` 在 **WB**（第 5 個週期）才把 a0 寫回暫存器檔，但下一條 `add a1, a0, a0` 在第 3 個週期的 **ID** 就要讀 a0。讀到的會是舊值！這叫做**資料危障**（data hazard，RAW：read after write）。

兩種解法：

1. **停頓**（stall）：讓 add 在 ID 等，直到 a0 寫回（暫存器檔在週期前半寫、後半讀，所以同一個週期可以讀到）。中間插入的空檔叫**氣泡**（bubble）。
2. **轉送**（forwarding / bypassing）：a0 的值其實在 addi 的 **EX 結束**時就算好了，存在 EX/MEM 管線暫存器裡。加一條線把它直接送到 add 的 ALU 輸入，就不用等。

## 沒有 forwarding {#watch-stall}

這一步**關掉了 forwarding**。單步執行，看時序圖中灰色的「·」格子：那是指令被卡在 ID 的停頓週期。

## 等待寫回 {#note-stall}

`add` 要等 `addi` 在 WB 寫回 a0 才能讀，所以在 ID 多等了 2 個週期；後面的指令也跟著被擋在 IF。

## 預測：停頓幾個週期？ {#predict-stalls}

沒有 forwarding 時，這個程式總共停頓幾個週期？（3 條指令各依賴前一條的結果）

## 說明 {#predict-stalls-explain}

每個相依都要等 2 個週期（ID 要等到生產者的 WB），3 個相依 × 2 = **6**。總週期從 9 變成 15。

## 打開 forwarding {#watch-forward}

現在 **forwarding 打開了**。再單步執行一次，看列旁邊的藍色標籤「a0 ← #1（EX/MEM）」：值是從前一條指令的 EX/MEM 暫存器直接送過來的。

## 轉送 {#note-forward}

沒有停頓：a0 在 addi 的 EX 結束時算出，add 在下一個週期的 EX 就用上了。

## 預測：有 forwarding 時 {#predict-forward}

有 forwarding 時，這個程式總共要幾個週期？

## 說明 {#predict-forward-explain}

**9**，和完全沒有相依時一樣：所有 ALU 指令之間的相依都能靠 forwarding 解決。

## 值從哪裡來？ {#quiz-path}

有 forwarding 時，`add a1, a0, a0` 的 a0 是從哪裡來的？

## 說明 {#quiz-path-explain}

**EX/MEM 管線暫存器**。forwarding 單元比較「EX/MEM 的目的暫存器」和「ID/EX 的來源暫存器」，相同就讓 ALU 的輸入多工器選擇轉送的值。若相隔兩條指令，則從 MEM/WB 轉送。
