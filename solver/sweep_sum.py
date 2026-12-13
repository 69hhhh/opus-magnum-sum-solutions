"""Search absolute-time tape edits. Verify any improvement on the serialized file."""
from cases import Case, board
import sys
from concurrent.futures import ProcessPoolExecutor

def edits(c,rows):
    n=len(rows[0])
    for j,r in enumerate(rows):
        def sub(s):
            return rows[:j]+(s,)+rows[j+1:]
        for k in range(n-1,max(-1,n-45),-1):
            if r[k]!='.':
                yield ('halt',j,k),sub(r[:k]+'.'*(n-k))
            if k and r[k-1]==r[k]:continue
            yield ('skip',j,k),sub(r[:k]+r[k+1:]+'.')
            if r[k:k+2] in ('Pp','pP','Rr','rR','Aa','aA','Ee','eE','..'):
                yield ('pair',j,k),sub(r[:k]+r[k+2:]+'..')
        for d in range(1,min(9,n)):
            yield ('early',j,d),sub(r[d:]+'.'*d)
            yield ('late',j,d),sub('.'*d+r[:-d])
    for k in reversed(range(n)):
        yield ('all',k),tuple(r[:k]+r[k+1:]+'.' for r in rows)

def search(pid):
    try:
        c=Case(pid)
    except Exception as exc:
        print('FAIL',pid,repr(exc),flush=True)
        return
    rows=c.rows
    note=[]
    best=c.ref[1:3]
    for _ in range(15):
        for action,trial in edits(c,rows):
            result=c.run(trial)
            if result and sum(result)<sum(best):
                note.append(action)
                m=c.save(trial,'sweep',note)
                rows=tuple(r[:m[1]] for r in trial)
                best=m[1:3]
                break
        else: break
    c.close()
    return pid,c.trials

if __name__=='__main__':
    with ProcessPoolExecutor(7) as p:
        for result in p.map(search,sys.argv[1:] or reversed(board('SUM'))):
            print(result,flush=True)
