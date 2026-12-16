(C) 正確：在 ID 階段加入 hazard detection unit，可在偵測到 `lw` 後緊接相依指令（load-use hazard）時及時插入 1 個 stall cycle。\
(A) 單發射管線理想 CPI 下限為 1；(B) 過深管線會增加 pipeline register 延遲與 hazard 懲罰；(D) MIPS 只需 2 個讀埠與 1 個寫埠；(E) ALU control 需等 Main control (50 ps) 完成後才執行，移至 ID 會拉長 ID 延遲至 100 ps 且無助縮短週期。
