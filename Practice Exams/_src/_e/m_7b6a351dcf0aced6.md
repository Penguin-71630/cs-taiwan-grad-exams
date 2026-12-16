Floyd-Warshall 演算法利用 dynamic programming（$d_{ij}^{(k)} = \min(d_{ij}^{(k-1)}, d_{ik}^{(k-1)} + d_{kj}^{(k-1)})$）求解 all-pairs shortest paths。\
Prim、Dijkstra、Huffman 與 Kruskal 演算法皆屬於 greedy algorithm。
