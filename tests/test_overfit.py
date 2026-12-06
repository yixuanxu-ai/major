import torch

from major.config import preset
from major.model import Major


def test_overfit_single_batch():
    torch.manual_seed(0)
    m = Major(preset("tiny", num_layers=2))
    toks = torch.randint(14, 8192, (2, 33))
    opt = torch.optim.AdamW(m.parameters(), lr=3e-3, weight_decay=0.0)
    first = None
    for step in range(150):
        loss = m.loss(toks[:, :-1], toks[:, 1:])
        first = first if first is not None else loss.item()
        opt.zero_grad()
        loss.backward()
        opt.step()
    assert first > 8.0 and loss.item() < 0.05, (first, loss.item())
