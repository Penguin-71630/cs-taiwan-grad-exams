L1 cache 位於處理器關鍵路徑，設計重點在最小化 hit time；L2 cache 則負責降低 miss rate 以減少昂貴的主記憶體存取。\
其餘皆錯：(a) write-back 只更新 cache，待替換時才寫回記憶體；(b) write-through 每次寫入皆寫至記憶體；(c) virtual memory 寫回磁碟代價過高，採用 write-back；(e) 提高 associativity 可降低 conflict misses。
