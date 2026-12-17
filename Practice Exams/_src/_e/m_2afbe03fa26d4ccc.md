第 $i$ 次合併（$i = 1, \dots, k-1$）將長度 $\frac{i n}{k}$ 與 $\frac{n}{k}$ 的兩個已排序串列合併，需時 $\Theta\!\left(\frac{(i+1)n}{k}\right)$。\
總時間為 $\sum_{i=1}^{k-1} \Theta\!\left(\frac{(i+1)n}{k}\right) = \Theta\!\left(\frac{n}{k} \cdot k^2\right) = \Theta(nk)$。
