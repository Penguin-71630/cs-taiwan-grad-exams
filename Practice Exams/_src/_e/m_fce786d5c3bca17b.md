第 6 條 `lw $t1, 0($t2)` 與第 7 條 `add $t1, $t1, $s1` 存在 load-use hazard 需 stall 1 cycle，第 10 cycle 各階段為 EX: 第 7 條 `add`、MEM: bubble、WB: 第 6 條 `lw`。\
EX 的 `add` 使 `RegDst = 1` (A)、`ALUSrc = 0`，MEM 為 bubble 使 `MemWrite = 0`；官方答案僅列 (A)（註：同周期 WB 為第 6 條 `lw`，嚴格而言 `MemToReg` 亦為 1）。
