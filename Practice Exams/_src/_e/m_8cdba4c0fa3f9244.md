(a) 錯誤：KMP 的 failure function 僅由 *pat* 計算，與 *text* 無關。\
(b)、(c) 正確：使用 failure function（KMP）可在 $O(m+n)$ 時間完成比對，暴力法則為 $O(mn)$。
