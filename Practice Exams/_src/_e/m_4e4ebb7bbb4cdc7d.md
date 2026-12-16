`(a)` 錯誤：對 $n$ 個頂點最多僅需 $n-1$ 次有效 Union（且若傳入非樹根的頂點，Union 需先 Find 樹根，無法在 $\Theta(1)$ 完成）。\
`(b)` 正確：Find($i$) 的時間取決於節點 $i$ 到樹根的路徑長；`(c)` 正確：weighting rule 可將樹高界在 $O(\log n)$，搭配 collapsing rule（path compression）可進一步縮短路徑長。
