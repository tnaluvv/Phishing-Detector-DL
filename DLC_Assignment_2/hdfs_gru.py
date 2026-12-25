"""HDFS sequence model and reproducible CPU training for Task 4."""
import copy
import random
from time import perf_counter

import numpy as np
import pandas as pd
import torch
from sklearn.metrics import average_precision_score
from torch import nn
from torch.nn.utils.rnn import pack_padded_sequence, pad_sequence

SEED = 42
BATCH = 256


def encode_events(texts, vocab, limit):
    """Map whitespace-separated event IDs to tensors. Reserve 0 for PAD and 1 for UNK."""
    rows = []
    for text in texts:
        events = text.split()
        if not events:
            raise ValueError("An HDFS trace must contain at least one event")
        rows.append(torch.tensor([vocab.get(e, 1) for e in events[:limit]], dtype=torch.long))
    return rows


def batch_inputs(rows):
    lengths = torch.tensor([len(row) for row in rows])
    return pad_sequence(rows, batch_first=True, padding_value=0), lengths


class BlockGRU(nn.Module):
    def __init__(self, vocab_size):
        super().__init__()
        self.embedding = nn.Embedding(vocab_size, 16, padding_idx=0)
        self.gru = nn.GRU(16, 64, num_layers=1, batch_first=True)
        self.output = nn.Linear(64, 1)

    def forward(self, tokens, lengths):
        embedded = self.embedding(tokens)
        packed = pack_padded_sequence(embedded, lengths.cpu(), batch_first=True,
                                      enforce_sorted=False)
        _, hidden = self.gru(packed)
        return self.output(hidden[-1]).squeeze(1)


@torch.inference_mode()
def batch_logits(model, rows):
    model.eval()
    return torch.cat([model(*batch_inputs(rows[i:i+BATCH]))
                      for i in range(0, len(rows), BATCH)])


def fit_gru(train_rows, y, val_rows, y_val, vocab_size):
    random.seed(SEED)
    np.random.seed(SEED)
    torch.manual_seed(SEED)
    net = BlockGRU(vocab_size)
    pos_weight = (y == 0).sum() / (y == 1).sum()
    criterion = nn.BCEWithLogitsLoss(pos_weight=pos_weight)
    optimizer = torch.optim.Adam(net.parameters(), lr=0.001)
    best_ap, stale, history = -1.0, 0, []
    for epoch in range(1, 11):
        start = perf_counter()
        net.train()
        total_loss = 0.0
        for ids in torch.randperm(len(y)).split(BATCH):
            inputs = batch_inputs([train_rows[i] for i in ids.tolist()])
            optimizer.zero_grad(set_to_none=True)
            loss = criterion(net(*inputs), y[ids])
            loss.backward()
            optimizer.step()
            total_loss += loss.item() * len(ids)

        z = batch_logits(net, val_rows)
        val_loss = criterion(z, y_val).item()
        ap = average_precision_score(y_val.numpy(), z.double().sigmoid().numpy())
        history.append(dict(epoch=epoch, train_loss=total_loss / len(y),
                            val_loss=val_loss, val_ap=ap))
        print(f"Epoch {epoch:2d} | loss {total_loss / len(y):.6f} | validation "
              f"{val_loss:.6f} | AP {ap:.9f} | {perf_counter()-start:.1f}s", flush=True)
        if ap > best_ap:
            best_ap, stale = ap, 0
            best_state = copy.deepcopy(net.state_dict())
        else:
            stale += 1
            if stale == 2:
                break
    net.load_state_dict(best_state)
    return net.eval(), pd.DataFrame(history)
