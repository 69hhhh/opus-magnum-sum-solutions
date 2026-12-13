"""Shorten the final production phase with independent cuts on up to two arms."""
from cases import Case,board
from blocks import top
from concurrent.futures import ProcessPoolExecutor
from itertools import combinations
import sys

def trials(rows,early):
    n=len(rows[0])
    for width in (1,2,3,4,6):
        left,right=(0,min(14,n-width)) if early else (max(0,n-width-18),n-width)
        cut=[{} for r in rows]
        for i,r in enumerate(rows):
            for k in range(left,right+1):
                cut[i].setdefault(r[:k]+r[k+width:],k)
        first=tuple(next(iter(opt)) for opt in cut)
        for j,opt in enumerate(cut):
            if not early:
                for k in range(left,right+1):
                    if k==left:continue
                    cols=tuple(r[:k]+r[k+width:] for r in rows)
                    for row,p in opt.items():
                        if p==k or row==cols[j]:continue
                        yield ('except',width,k,j,p),cols[:j]+(row,)+cols[j+1:]
        if width>3 or (not early and len(rows)>5):continue
        for i,j in combinations(range(len(rows)),2):
            for a,x in cut[i].items():
                if a==first[i]:continue
                for b,y in cut[j].items():
                    if b==first[j] or abs(x-y)>9:continue
                    trial=list(first)
                    trial[i]=a
                    trial[j]=b
                    yield ('two',width,left,i,x,j,y),tuple(trial)

def optimize(pid):
    c=Case(pid)
    state=top(pid)
    rows=c.rows
    note=[]
    if state:
        rows=tuple(r[:state['metrics'][1]] for r in state['rows'])
        note=state['note']
    best=c.run(rows)
    for early in (True,False):
        for _ in range(6):
            seen=set()
            for act,trial in trials(rows,early):
                if trial in seen:continue
                seen.add(trial)
                v=c.run(trial)
                if v and sum(v)<sum(best):
                    note.append(act)
                    m=c.save(trial,'finish',note)
                    rows=tuple(r[:m[1]] for r in trial)
                    best=m[1:3]
                    break
            else:break
    c.close()
    return pid,c.trials

if __name__=='__main__':
    with ProcessPoolExecutor(7) as p:
        for result in p.map(optimize,sys.argv[1:] or board('SUM')):
            print(result,flush=True)
