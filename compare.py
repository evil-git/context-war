"""Reproduce the synthetic benchmark from the release root."""
import sys
import hashlib
from pathlib import Path
from statistics import mean
from benchmark import baseline
import engine
from test_engine import score

for line in Path("benchmark/SHA256SUMS").read_text().splitlines():
    digest,path=line.split()
    assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==digest

def cases():
    lines = Path("benchmark/frozen.txt").read_text().splitlines()
    if "--fresh" in sys.argv:
        lines += Path("benchmark/fresh.txt").read_text().splitlines()
    for i,line in enumerate(lines,1):
        key,*docs=line.split("|")
        label,*sets=key.split()
        ids=dict(zip("PABC",docs,strict=False))
        assert len(ids)==len(docs) and all(set(s)<=ids.keys() for s in sets)
        for j in range(26):
            ids[f"N{j}"]=("Draft policy: CGPA 10","Cafeteria schedule","WhatsApp: CGPA 4","Workshop notice")[j%4]+f" · Zone {j}"
        data=dict(question="Does Dev qualify for the Vega drive?",case_id=str(i),
                  documents=[dict(id=k,text=t) for k,t in ids.items()])
        yield i,data,ids,dict(E="eligible",I="ineligible",U="insufficient_info")[label],sets

def evaluate(module,data,ids,label,sets):
    answer=module.solve(data)[0]
    assert answer==module.solve(dict(data,documents=data["documents"][::-1]))[0]
    total=score(answer,ids,label,*sets)
    correct=int(answer['decision']==label)
    citations=','.join(answer['evidence'])
    return (correct,total-40*correct,total,f"{answer['decision']} [{citations}]")

if __name__=="__main__":
    rows=[]
    print("|Case|Expected|Baseline|D / E / total|Revision|D / E / total|")
    print("|---|---|---|---|---|---|")
    for i,data,ids,label,sets in cases():
        if i>24 and "--all" not in sys.argv: break
        pair=[evaluate(m,data,ids,label,sets) for m in (baseline,engine)]
        rows.append(pair)
        print(f"|{i}|{label} {' or '.join(sets)}|"+''.join(f"{r}|{40*d} / {e:.2f} / {s:.2f}|" for d,e,s,r in pair))
    print()
    for name,part in [('Development',rows[:24]),('Examined',rows[24:32]),('Fresh',rows[32:]),('Overall',rows)]:
        if not part: continue
        for version,vals in zip(['baseline','revision'],zip(*part)):
            d,e,s,_=zip(*vals)
            print(f"- {name} {version} — {sum(d)}/{len(d)} decisions, {mean(e):.2f}/60 evidence, {mean(s):.2f}/100 total")
