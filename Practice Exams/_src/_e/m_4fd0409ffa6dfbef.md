`strcpy` 不檢查長度易造成 buffer overflow；使用 `strncpy(buffer, argv[1], sizeof(buffer)-1)` 可限制複製字元數並預留最後 1 byte 放置結尾字元 `'\0'`，避免越界寫入。
