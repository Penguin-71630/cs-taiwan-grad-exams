(B) 錯誤：在多處理器系統中，若多個行程以相反順序搶占多把 spinlock（形成 circular wait），或重複鎖定同一把 spinlock，依然會發生 deadlock。
