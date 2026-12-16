同行程的 threads 共用 global/static 變數（data/BSS）與 heap，各自獨立擁有 stack（區域變數）。\
(A) `buffer[0]` 位於 `malloc` 配置的 heap，(C) `static` 變數 `i, j, k` 與 (D) 全域變數 `a, b, c` 皆為共用；(B) `ptr2` 與 (E) `buffer2` 為區域變數，存於各 thread 的 stack。
