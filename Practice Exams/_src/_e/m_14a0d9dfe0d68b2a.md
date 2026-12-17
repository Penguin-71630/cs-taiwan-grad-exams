ProgramX 是純 CPU-bound 的無窮迴圈 `while(1);`，不觸發 I/O（不會進入 waiting）也不會結束（不會進入 terminated）。\
Core i5 僅有少數核心可同時處於 running (d)，1,000 個行程中絕大多數都在排隊等待排程，即 ready 狀態 (c)。
