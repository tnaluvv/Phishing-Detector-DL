"""Character-level URL classifier for DLC Assignment 2. Input strings stay offline."""
import copy
import random
from time import perf_counter

import numpy as np
import pandas as pd
import torch
from sklearn.metrics import average_precision_score
from torch import nn

SEED = 42
BATCH = 256


def encode(urls, vocab, length):
    """Keep the prefix, right-pad with zero and reserve 1 for unseen characters."""
    x = np.zeros((len(urls), length), dtype=np.int64)
    for i, url in enumerate(urls):
        prefix = url[:length]
        x[i, :len(prefix)] = [vocab.get(c, 1) for c in prefix]
    return torch.from_numpy(x)


class CharCNN(nn.Module):
    def __init__(self, vocab_size):
        super().__init__()
        self.embedding = nn.Embedding(vocab_size, 32, padding_idx=0)
        self.conv = nn.Conv1d(32, 128, kernel_size=5)
        self.dropout = nn.Dropout(0.3)
        self.linear = nn.Linear(128, 1)

    def forward(self, x):
        lengths = x.ne(0).sum(dim=1)
        z = self.embedding(x).transpose(1, 2)
        h = self.conv(z).relu()
        # Only complete windows enter the max. ReLU makes zero a safe floor.
        positions = torch.arange(h.size(2), device=x.device)
        valid = positions[None, :] + 5 <= lengths[:, None]
        pooled = h.masked_fill(~valid[:, None, :], 0).amax(dim=2)
        return self.linear(self.dropout(pooled)).squeeze(1)


@torch.inference_mode()
def logits(model, x):
    model.eval()
    return torch.cat([model(batch) for batch in x.split(BATCH)])


def train_cnn(x, y, x_val, y_val, vocab_size):
    random.seed(SEED)
    np.random.seed(SEED)
    torch.manual_seed(SEED)
    model = CharCNN(vocab_size)
    weight = (y == 0).sum() / (y == 1).sum()
    loss_fn = nn.BCEWithLogitsLoss(pos_weight=weight)
    optimizer = torch.optim.Adam(model.parameters(), lr=1e-3)
    best_ap, stale, history = -1.0, 0, []
    for epoch in range(1, 11):
        start = perf_counter()
        model.train()
        loss_sum = 0.0
        for ids in torch.randperm(len(y)).split(BATCH):
            optimizer.zero_grad(set_to_none=True)
            loss = loss_fn(model(x[ids]), y[ids])
            loss.backward()
            optimizer.step()
            loss_sum += loss.item() * len(ids)
        val_logits = logits(model, x_val)
        val_loss = loss_fn(val_logits, y_val).item()
        ap = average_precision_score(y_val.numpy(), val_logits.sigmoid().numpy())
        history.append(dict(epoch=epoch, train_loss=loss_sum / len(y),
                            val_loss=val_loss, val_ap=ap))
        print(f"Epoch {epoch:2d} | train {loss_sum/len(y):.6f} | val {val_loss:.6f} | "
              f"AP {ap:.9f} | {perf_counter()-start:.1f}s", flush=True)
        if ap > best_ap:
            best_ap, stale = ap, 0
            best_state = copy.deepcopy(model.state_dict())
        else:
            stale += 1
            if stale == 2:
                break
    model.load_state_dict(best_state)
    return model.eval(), pd.DataFrame(history)
