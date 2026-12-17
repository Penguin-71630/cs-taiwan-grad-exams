該架構的 ridge point 為 $16\text{ GFLOPs/s} \div 16\text{ GB/s} = 1\text{ FLOP/byte}$，程式的 arithmetic intensity 介於 $0.5$ 至 $2\text{ FLOPs/byte}$，同時橫跨 memory-bound 與 compute-bound 階段。\
因此改善 memory-bound 的 (a) software prefetching、(d) 提升 data locality，以及改善 compute-bound 的 (b) loop unrolling、(c) SIMD 皆能提升整體效能。
