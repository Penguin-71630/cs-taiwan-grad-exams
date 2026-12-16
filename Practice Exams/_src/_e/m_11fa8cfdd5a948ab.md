Disk device driver 是處理 page fault 與存取 swap space 所必需的核心程式，若被 paged out 將無法再將自己讀回記憶體，故必須常駐（pinned）。\
其餘如 user page tables、memory-mapped files 與 shared memory 皆可被 paged out。
