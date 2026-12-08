#!/usr/bin/env python3
"""Chat with Major in PyTorch.   pip install torch numpy sentencepiece   then   python chat.py          (or: python chat.py "tell me a joke")

In your own code:
    from chat import Chat
    c = Chat(); print(c.say("hi there"))"""
import glob, os, re, sys
import torch
from major.cact import CactFile
from major.model import Major
from major.sample import STOP, SampleParams, Sampler, maths_ids, next_id, uncomma
from major.tokenizer import Tokenizer

HERE = os.path.dirname(os.path.abspath(__file__))
PLAN = re.compile(r"^\s*Thinking:.*?\bAnswer:\s*(.*)$", re.S)
LOOP = re.compile(r"(.{1,12}?)\1{11,}$", re.S)


class Chat:
    def __init__(self, path=None, temperature=0.3, max_new=256, seed=1234567):
        path = path or glob.glob(os.path.join(HERE, "*.cact"))[0]
        blob = CactFile(path)
        self.model = Major(blob.config()).eval()
        self.model.load_tensors(blob.named_tensors())      # the 2-bit weights, unpacked
        self.model.set_kv8(True)                           # int8 cache, as on the chip
        self.tok = Tokenizer(os.path.join(HERE, "tokenizer.model"))
        self.params = SampleParams(temperature=temperature, max_new=max_new, seed=seed, calc=any(x in os.path.basename(path) for x in ("think", "flash")))      # these models have a calculator for their sums
        self.sampler, self.turns = Sampler(self.params, maths_ids(self.tok)), []

    @torch.no_grad()
    def say(self, text, show_plan=False):
        """One turn. Major 1 Think's plan is returned only with show_plan=True, and is never kept in the history."""
        self.turns.append(("user", uncomma(text) if self.params.calc else text))
        ids = self.tok.chat_prompt(self.turns)
        self.sampler.hist, reply, queue = list(ids), [], []
        for _ in range(self.params.max_new):
            nid = next_id(self.sampler, self.tok, self.model(torch.tensor([ids]))[0, -1].numpy(), reply, queue)
            if nid in STOP:
                break
            reply.append(nid); ids.append(nid); self.sampler.hist.append(nid)
            if LOOP.search(self.tok.decode(reply[-60:])):
                break
        full = self.tok.decode(reply).strip()
        m = PLAN.match(full)
        answer = m.group(1).strip() if m else "Sorry, I couldn't read that one." if full.startswith("Thinking:\n") else full
        self.turns.append(("assistant", answer))
        return full if show_plan else answer


if __name__ == "__main__":
    c = Chat()
    if len(sys.argv) > 1:
        print(c.say(" ".join(sys.argv[1:]), show_plan=True))
    else:
        print("Major. Press ctrl+c to quit.")
        try:
            while True:
                print(c.say(input("> "), show_plan=True) + "\n")
        except (KeyboardInterrupt, EOFError):
            print()
