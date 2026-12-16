(B) **錯誤**，Floyd-Warshall 採用 dynamic programming，可正確處理含負權邊（negative-weight edges）的有向圖（前提是無負環），時間複雜度為 $\Theta(|V|^3)$。\
（註：(D) 嚴格而言亦有誤，因可藉由檢查對角線 $d_{ii} < 0$ 偵測負環，但 (B) 為最明顯錯誤。）
