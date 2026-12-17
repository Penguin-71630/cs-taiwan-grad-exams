在 UNIX-like 系統中，檔案的 metadata（包含 permission bits、擁有者、大小與 block 指標）皆儲存在 inode 中。\
File descriptor table 與 system-wide file table 僅記錄開啟模式、目前存取位置（offset）與指向 in-memory inode 的指標。
