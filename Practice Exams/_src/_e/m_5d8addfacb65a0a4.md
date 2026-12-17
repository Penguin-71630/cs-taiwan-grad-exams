2's complement 加法中，MSB full adder 的 carry-in 與 carry-out 不同（$C_{\text{in}}\oplus C_{\text{out}}=1$）即代表發生 signed overflow。\
其餘皆錯：(a) `j` 不做 sign extension；(b) sign bit 為 1 代表負數；(c) 範圍應為 $-2^{n-1}\sim 2^{n-1}-1$ 且僅有一個 0；(e) 一正一負相加絕不會 overflow。
