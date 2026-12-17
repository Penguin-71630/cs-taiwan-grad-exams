(a) 正確：BFS 與 Union-Find 皆可求無向圖的 connected components（等價類）。\
(b) 錯誤：DFS 與 BFS 求連通分量時間皆為 $\Theta(n+m)$，DFS 效能並不優於 BFS。\
(c) 錯誤：圖很大時 DFS 與 BFS 皆須儲存整個圖（$\Theta(n+m)$ 空間），反而是 Union-Find 可逐邊處理、僅需 $\Theta(n)$ 空間最省記憶體。
