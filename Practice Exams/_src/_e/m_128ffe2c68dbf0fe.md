`x` 已成為新的尾節點，原本 `x->next` 仍指向新串列頭，須設 `x->next = NULL;` 作為結尾以避免形成 cycle。
