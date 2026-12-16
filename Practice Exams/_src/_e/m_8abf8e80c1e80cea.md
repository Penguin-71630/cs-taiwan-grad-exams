套用 Master Theorem：$a=7, b=2$，故 $n^{\log_b a} = n^{\log_2 7} \approx n^{2.807}$。\
因 $f(n) = n^3 = \Omega(n^{\log_2 7 + \epsilon})$ 且滿足 regularity condition $7(n/2)^3 = \frac{7}{8}n^3 \le c n^3$（取 $c=7/8<1$），屬 Case 3，得 $T(n) = \Theta(n^3)$。
