`PC + 4 = 0x00000044`。`beq` 採 16-bit signed offset 左移 2 位（範圍 `[-0x20000, +0x1FFFC]`），可回跳 wrap-around 至 `0xFFFFFF00`（offset = `-0x144`），故 (B) 正確、`0x00080040` 超出範圍（(A) 錯）。\
`j` 保留 `PC + 4` 最高 4 bits（`0x0`），可達範圍為 `0x00000000`\~`0x0FFFFFFC`，故可達 `0x08000040`（(C) 正確），無法達 `0xFFFFFF00`（(D) 錯）。
