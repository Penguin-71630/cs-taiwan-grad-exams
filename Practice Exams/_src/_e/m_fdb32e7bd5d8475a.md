Q23: 8 B/block、direct-mapped（2 sets，index $= \lfloor \text{addr}/8 \rfloor \bmod 2$）：依序存取 2 (M)、14 (M)、0 (H)、17 (M，取代 0)、12 (H)、3 (M)，共 2 次 hit。\
Q24: 4 B/block、2-way set associative（2 sets，index $= \lfloor \text{addr}/4 \rfloor \bmod 2$）：依序存取 2 (M)、14 (M)、0 (H)、17 (M，與 0 同 set 但有 2 ways 不取代)、12 (H)、3 (H)，共 3 次 hit。
