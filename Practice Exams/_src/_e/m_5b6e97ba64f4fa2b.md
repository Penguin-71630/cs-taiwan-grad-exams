Zero-capacity（no buffering）message passing 採 rendezvous 機制，sender 必須 block 直到 receiver 接收訊息。\
(A) 跨 processor 遷移會破壞 cache affinity；(B) 固定優先權會導致 low-priority process starvation；(C) 多核可平行執行同一 process 的多個 kernel threads。
