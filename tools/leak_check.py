import json,re,collections,glob,os,sys
sys.path.insert(0,'.')
from major.tokenizer import Tokenizer
from tools.make_context_data import load_convs
tok=Tokenizer(); norm=lambda x:" ".join(re.sub(r"[^a-z0-9 ]"," ",x.lower()).split())
mix=json.loads(re.search(r"--mixture '(\{.*?\})'",open("runs/m45_think7.args").read()).group(1))
seen=collections.defaultdict(collections.Counter); turns=0
for n in mix:
    root="runs/data_think" if n.startswith("chat_th_") else "runs/data_mirror"
    for c in load_convs(tok,root,n):
        us=[t for r,t in c if r=="user"]
        if us: seen[norm(us[-1])][n]+=1; turns+=1
print("training examples scanned:",turns)
def rep(name,items):
    hit=[(x,seen[norm(x)]) for x in items if norm(x) in seen]
    print(f"\n{name}: {len(hit)} of {len(items)} answered prompts also appear as an answered prompt in training")
    for x,c in hit[:14]: print("   ",repr(x)[:60],dict(c.most_common(3)))
    return {norm(x) for x,_ in hit}
M=json.load(open("evals/king_test.json")); P=[l.rstrip("\n") for l in open("evals/king_test.txt")]
by=collections.defaultdict(list)
for p,m in zip(P,M): by[m["cat"]].append(p.split("||")[-1])
leaks={}
for c,v in by.items(): leaks[c]=rep("king_test/"+c,v)
C=[l.rstrip("\n").split("||") for l in open("evals/convo_test.txt")]; CM=json.load(open("evals/convo_test.json"))
th=[c for c,m in zip(C,CM) if m["kind"]=="thread"]
for i,n in enumerate(["opener","short answer","detail","unfinished","later detail"]): rep("convo/"+n,[c[i] for c in th])
rep("convo/intro",[c[0] for c,m in zip(C,CM) if m["kind"]=="intro"]); rep("convo/follow",[c[1] for c,m in zip(C,CM) if m["kind"]=="follow"])
L=[l.rstrip("\n").split("||") for l in open("evals/longrecall_test.txt")]
rep("recall/question (expected: the question is generic)",[c[-1] for c in L]); rep("recall/stated fact",[c[0] for c in L])
facts=collections.Counter()
for n in ("chat_th_longctx","chat_th_unknown","chat_th_intros"):
    for c in load_convs(tok,"runs/data_think",n):
        for r,t in c:
            if r=="user": facts[norm(t)]+=1
print("\nrecall facts stated anywhere in the memory training sets:",sum(norm(c[0]) in facts for c in L),"of",len(L))
rep("arithmetic",[l.rstrip("\n").split("||")[-1] for l in open("evals/reasoning_test.txt") if l.strip() and not l.startswith("#")])
