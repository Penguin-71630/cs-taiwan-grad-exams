`strcpy(buffer, argv[1])` 未檢查輸入長度是否超過 `BUFFER_SIZE` (A)，存在 stack-based buffer-overflow 漏洞 (B)，過長輸入可覆寫 stack 上的 return address 以劫持控制流 (C)。\
(D) 錯：`strncpy()` 可指定複製上限長度，行為與無邊界檢查的 `strcpy()` 不同。
