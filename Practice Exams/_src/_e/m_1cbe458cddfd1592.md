(B) 錯誤：$f(n)=O(g(n))$ 無法推出 $2^{f(n)}=O(2^{g(n)})$；反例取 $f(n)=2n$、$g(n)=n$，則 $f(n)=O(g(n))$，但 $2^{2n}=4^n \neq O(2^n)$。\
其餘皆正確，例如 (D) 因 $[\log\log n]! \le (\log\log n)^{\log\log n} = o(n)$。
