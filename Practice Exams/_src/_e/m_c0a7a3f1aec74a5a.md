`(E)` **錯誤**：Dijkstra algorithm 僅要求邊權非負；只要沒有負權邊，即使圖中含有 cycle 仍能正確求出單源最短路徑。\
其餘 `(A)` 至 `(D)` 皆正確：DAG 可藉由 topological sort 在 $O(V+E)$ 求最短路徑，Bellman-Ford 求 single-source，Floyd-Warshall 求 all-pairs。
