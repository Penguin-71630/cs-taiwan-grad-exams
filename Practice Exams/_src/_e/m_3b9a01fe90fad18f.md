Three-level paging 下 TLB hit 需存取記憶體 $1$ 次、miss 需 $3+1=4$ 次；設原記憶體存取時間為 $m$，則 $0.9(20+m)+0.1(20+4m)=20+1.3m=202 \Rightarrow m=140\text{ ns}$。\
記憶體加速至 $m'=70\text{ ns}$ 後，$T=20+1.3\times 70=111\text{ ns}$，故 $\text{round}(111)\bmod 5=1$。
