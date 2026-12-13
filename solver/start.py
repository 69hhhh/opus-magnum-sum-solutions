"""Re-synchronize the first few pickups, preserving the remaining program."""
import sys
from concurrent.futures import ProcessPoolExecutor
from cases import Case,board
from blocks import top

def heads(rows,n):
    for d in range(min(20,n//3),0,-1):
        cut=tuple(r[d:] for r in rows)
        for j,r in enumerate(rows):
            if r[:d+6].strip('.')=='':
                continue
            seen=set()
            for end in range(d,min(n,d+15)):
                k=end-d
                choices=[('.'*k+r[end:],('delay',k)),(r[:k]+r[end:],('keep',k))]
                for start in [0,1,2]:
                    if start<k and k<=7:
                        choices.append((r[:start]+r[d+start:end]+r[end:],('head',start)))
                for row,action in choices:
                    if row in seen:continue
                    seen.add(row)
                    yield ('start',d,j,action),cut[:j]+(row,)+cut[j+1:]
        for k in range(1,10):
            if k+d>=n:break
            s=tuple(r[:k]+r[d+k:] for r in rows)
            for j,r in enumerate(rows):
                if s[j]==cut[j]:continue
                yield ('one',d,j,k),s[:j]+(cut[j],)+s[j+1:]

def optimize(pid):
    c=Case(pid)
    state=top(pid)
    rows=c.rows
    note=[]
    if state:
        rows=tuple(r[:state['metrics'][1]] for r in state['rows'])
        note=state['note']
    best=c.run(rows)
    for _ in range(6):
        for act,trial in heads(rows,len(rows[0])):
            v=c.run(trial)
            if v and sum(v)<sum(best):
                note.append(act)
                m=c.save(trial,'start',note)
                rows=tuple(r[:m[1]] for r in trial)
                best=m[1:3]
                break
        else:break
    c.close()
    return pid,c.trials

if __name__=='__main__':
    with ProcessPoolExecutor(7) as p:
        for result in p.map(optimize,sys.argv[1:] or reversed(board('SUM'))):
            print(result,flush=True)
