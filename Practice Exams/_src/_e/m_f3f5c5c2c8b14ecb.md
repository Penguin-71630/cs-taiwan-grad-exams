由於 David 的公鑰 `KPD` 公開且可能明文僅 `"PURCHASE"` 與 `"SELL"` 兩種，在未加隨機 padding 的 RSA 下，任何截獲密文者皆可用 `KPD` 分別加密這兩個字串比對，立即得知原文。
