前 5 條指令無 load-use stall，第 5 cycle 各階段為 IF: 第 5 條 `add`、ID: 第 4 條 `add`、EX: 第 3 條 `lw`、MEM: 第 2 條 `sw`、WB: 第 1 條 `add`。\
EX 的 `lw` 使 `RegDst = 0`、`ALUSrc = 1` (B)，MEM 的 `sw` 使 `MemWrite = 1` (D)；依官方答案亦選 `MemToReg` (C)（註：嚴格依 WB 階段第 1 條 `add`，該訊號應為 0）。
