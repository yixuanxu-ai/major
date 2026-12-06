#!/usr/bin/env python3
"""All 100 eval prompts with replies, one table, for human judging.

  python tools/make_report.py --q2 runs/m45_sft/engine_q2_t03.jsonl \
     [--fp runs/m45_sft/torch_fp.jsonl] --grades evals/grades_major_t03.json \
     --out evals/results_major.md
"""
import argparse
import json


def load(path):
    out = {}
    for line in open(path):
        r = json.loads(line)
        out[r["i"]] = r["turns"]
    return out


def cell(turns):
    if len(turns) == 1:
        return turns[0]["reply"].strip().replace("\n", " ").replace("|", "\\|")
    return " <br>".join(f"**{k+1}.** " + t["reply"].strip().replace("\n", " ").replace("|", "\\|")
                        for k, t in enumerate(turns))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--q2", required=True)
    ap.add_argument("--fp")
    ap.add_argument("--grades")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    q2 = load(a.q2)
    fp = load(a.fp) if a.fp else {}
    gr = json.load(open(a.grades)) if a.grades else None
    with open(a.out, "w") as f:
        f.write("# major: 100 fixed prompts (never seen in training)\n\n")
        if gr:
            f.write(f"Model: {gr['model']}. Sampling: {gr['sampling']}.  \n")
            f.write(f"Grading: {gr['grader']}.  \n**Pass: {gr['pass_count']}/100.**\n\n")
        hdr = "| # | Prompt | Q2 reply (deployed engine) |" + (" FP reply (PyTorch) |" if fp else "") \
            + (" Grade |" if gr else "")
        f.write(hdr + "\n")
        f.write("|" + "---|" * (hdr.count("|") - 1) + "\n")
        for i in sorted(q2):
            turns = q2[i]
            prompt = " / ".join(t["user"] for t in turns).replace("|", "\\|")
            row = f"| {i+1} | {prompt} | {cell(turns)} |"
            if fp:
                row += f" {cell(fp.get(i, []))} |"
            if gr:
                g = gr["grades"][str(i + 1)]
                row += f" {'✅' if g['pass'] else '❌'} {g['note']} |"
            f.write(row + "\n")
    print("wrote", a.out)


if __name__ == "__main__":
    main()
