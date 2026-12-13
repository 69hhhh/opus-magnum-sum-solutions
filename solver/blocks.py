"""Delete whole intervals in the first or last part of a solve."""
from cases import OUT, Case, board, json
from concurrent.futures import ProcessPoolExecutor
import sys

def top(pid):
    files=sorted(OUT.glob(pid+'-*-*.json'),key=lambda f:int(f.stem.split('-')[1]))
    if not files: return None
    return json.loads(files[0].read_bytes())

def blocks(pid):
    c=Case(pid)
    state=top(pid)
    rows=c.rows
    note=[]
    if state:
        rows=tuple(r[:state['metrics'][1]] for r in state['rows'])
        note=state['note']
    best=c.run(rows)
    for turn in range(8):
        n=len(rows[0])
        winner=None
        for width in range(min(n-1,16),0,-1):
            for k in range(n-width+1):
                if min(k,n-width-k)>30 and width>4:continue
                trial=tuple(r[:k]+r[k+width:] for r in rows)
                result=c.run(trial)
                if result and sum(result)<sum(best):
                    winner=(trial,('block',k,width))
                    best=result
        if not winner:break
        trial,act=winner
        note.append(act)
        m=c.save(trial,'block',note)
        rows=tuple(r[:m[1]] for r in trial)
        best=m[1:3]
    c.close()
    return pid,c.trials

if __name__=='__main__':
    with ProcessPoolExecutor(7) as p:
        for result in p.map(blocks,sys.argv[1:] or reversed(board('SUM'))):
            print(result,flush=True)
