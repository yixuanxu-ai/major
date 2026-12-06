"""The Needle 2 SentencePiece BPE tokenizer (8192 pieces), reused unchanged.

Special ids are fixed by the Needle recipe (cactus v2.0.4 tokenizer.py):
  0 pad, 1 eos, 2 bos, 3 unk, 4 <|im_start|>, 5 <|im_end|>, 6 <think>, 7 </think>,
  8 <tools>, 9 </tools>, 10 <tool_call>, 11 </tool_call>, 12 <tool_result>,
  13 </tool_result>.

Chat format for `major` (ChatML, as Needle uses):
  <|im_start|>user\n{text}<|im_end|>\n<|im_start|>assistant\n{reply}<|im_end|>
"""
from __future__ import annotations

import os
import struct

import sentencepiece as spm

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_MODEL = os.path.join(ROOT, "assets", "needle2", "tokenizer", "tokenizer.model")

PAD_ID, EOS_ID, BOS_ID, UNK_ID = 0, 1, 2, 3
IM_START_ID, IM_END_ID = 4, 5
IM_START, IM_END = "<|im_start|>", "<|im_end|>"
NEWLINE_ID = 24  # '<0x0A>': newline is always this byte-fallback token
CHAT_MARKERS = ["<|im_start|>", "<|im_end|>", "<think>", "</think>", "<tools>",
                "</tools>", "<tool_call>", "</tool_call>", "<tool_result>",
                "</tool_result>"]

TK_NORMAL, TK_UNKNOWN, TK_CONTROL, TK_USER_DEFINED, TK_BYTE = 0, 1, 2, 3, 4


class Tokenizer:
    def __init__(self, path: str = DEFAULT_MODEL):
        self.sp = spm.SentencePieceProcessor()
        self.sp.Load(path)
        self.path = path

    @property
    def vocab_size(self):
        return self.sp.GetPieceSize()

    def encode(self, text: str) -> list[int]:
        return self.sp.Encode(text, out_type=int)

    def decode(self, ids) -> str:
        return self.sp.Decode([int(i) for i in ids])

    # ------------------------------------------------------------- chat
    @staticmethod
    def render(turns, add_generation=True) -> str:
        s = "".join(f"{IM_START}{role}\n{text}{IM_END}\n" for role, text in turns)
        return s + (f"{IM_START}assistant\n" if add_generation else "")

    def chat_prompt(self, turns, add_generation=True) -> list[int]:
        """Encode a whole conversation in one call, exactly as the engine does
        (one leading dummy space, markers atomic)."""
        return self.encode(self.render(turns, add_generation))

    def chat_example(self, turns):
        """(ids, mask): mask is 1 on assistant reply tokens and their closing
        <|im_end|>, the only tokens trained on in chat SFT."""
        ids = self.encode(self.render(turns, add_generation=False))
        roles = [r for r, _ in turns]
        mask = [0] * len(ids)
        turn, i = -1, 0
        while i < len(ids):
            if ids[i] == IM_START_ID:
                turn += 1
                j = i + 1
                while j < len(ids) and ids[j] != NEWLINE_ID:
                    j += 1
                if turn < len(roles) and roles[turn] == "assistant":
                    k = j + 1
                    while k < len(ids) and ids[k] != IM_END_ID:
                        mask[k] = 1
                        k += 1
                    if k < len(ids):
                        mask[k] = 1
                    i = k
                else:
                    i = j
            i += 1
        return ids, mask

    # ------------------------------------------------------------- .cact
    def cact_blob(self) -> bytes:
        """RAW tokenizer tensor, as cactus v2.0.4 export._tokenizer_blob."""
        sp = self.sp
        n = sp.GetPieceSize()
        markers = set(CHAT_MARKERS)
        dummy = 1 if sp.IdToPiece(sp.Encode("a", out_type=int)[0]).startswith("▁") else 0
        out = bytearray(struct.pack("<IIIIIBBH", n, PAD_ID, EOS_ID, BOS_ID, UNK_ID, dummy, 1, 0))
        for i in range(n):
            piece = sp.IdToPiece(i)
            if sp.IsControl(i):
                t = TK_CONTROL
            elif sp.IsUnknown(i):
                t = TK_UNKNOWN
            elif sp.IsByte(i):
                t = TK_BYTE
            elif piece in markers:
                t = TK_USER_DEFINED
            else:
                t = TK_NORMAL
            b = piece.encode("utf-8")
            out += struct.pack("<fBH", sp.GetScore(i), t, len(b)) + b
        return bytes(out)
