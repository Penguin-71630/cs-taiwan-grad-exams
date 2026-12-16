(A)(B) 視參考字串而定，LRU 通常優於 FIFO，但特定存取序列（如長度比 frame 數多 1 的循環存取）下 FIFO 可反超 LRU；(C) 例如所有 page 僅存取一次或完全裝入 frames 時，三者 page faults 數相同。\
(D) LRU 屬 stack algorithm，不具 Belady's anomaly；(E) OPT 需預知未來存取序列，無法在真實 OS 實作。
