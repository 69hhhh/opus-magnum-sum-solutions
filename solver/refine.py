"""Prune unneeded tails and test synchronized retiming or alternative primitive actions."""
import sys
import itertools
from concurrent.futures import ProcessPoolExecutor
from cases import Case,OUT,json,board

def options(c,rows,mode):
    n=len(rows[0])
    if mode=='group':
        # A suffix shifted by one cycle only affects the arms that still move.
        for i in list(range(min(n,25)))+list(range(n-1,max(24,n-29),-1)):
            columns=[r[:i]+r[i+1:]+'.' for r in rows]
            active=[j for j,v in enumerate(columns) if v!=rows[j]]
            for k in range(2,min(7,len(active)+1)):
                for js in itertools.combinations(active,k):
                    if len(active)>5 and k not in (2,len(active)-1,len(active)):continue
                    if not any(rows[j][i]!='.' for j in js) and i and all(rows[j][i-1]=='.' for j in js):continue
                    yield ('group',i,js),tuple(columns[j] if j in js else orig for j,orig in enumerate(rows))
        return
    for j,r in enumerate(rows):
        def sub(s):
            return rows[:j]+(s,)+rows[j+1:]
        if mode=='ends':
            for i in range(n-1,-1,-1):
                if i==0 or r[i-1]!=r[i]:
                    yield ('early',j,i),sub(r[:i]+r[i+1:]+'.')
                    if i<n-1:yield ('delay',j,i),sub(r[:i]+'.'+r[i:-1])
                if r[i:i+2] in ('Rr','rR','pP','Pp','Aa','aA','eE','Ee','..','Gg'):
                    yield ('pair',j,i),sub(r[:i]+r[i+2:]+'..')
                    yield ('blank2',j,i),sub(r[:i]+'..'+r[i+2:])
                if r[i]!='.':
                    yield ('erase',j,i),sub(r[:i]+'.'+r[i+1:])
                    if i and r[i-1]!=r[i]:
                        yield ('swap',j,i),sub(r[:i-1]+r[i]+r[i-1]+r[i+1:])
        elif mode=='change':
            alphabet='.RrGgPp'+('Aa' if 'A' in r or 'a' in r else '')+('Ee' if c.arms[j][0]=='piston' else '')
            for i in list(range(min(n,18)))+list(range(n-1,max(17,n-26),-1)):
                for ch in alphabet:
                    if ch!=r[i]:
                        yield ('change',j,i,ch),sub(r[:i]+ch+r[i+1:])
        elif mode=='prune':
            for i in range(max(0,n-36),n):
                if r[i]!='.': yield ('stop',j,i),sub(r[:i]+'.'*(n-i))

def optimize(pid):
    c=Case(pid)
    previous=sorted(OUT.glob(pid+'-*-*.json'),key=lambda f:int(f.stem.split('-')[1]))
    rows=c.rows
    note=[]
    if previous:
        info=json.loads(previous[0].read_bytes())
        note=info['note']
        rows=tuple(r[:info['metrics'][1]] for r in info['rows'])
    best=c.run(rows)
    for turn in range(10):
        gain=False
        for mode in ('prune','group','ends','change'):
            for act,trial in options(c,rows,mode):
                result=c.run(trial)
                if not result or sum(result)>=sum(best):continue
                note.append(act)
                m=c.save(trial,'refine',note)
                best=m[1:3]
                rows=tuple(r[:m[1]] for r in trial)
                gain=True
                break
            if gain:break
        if not gain:break
    c.close()
    return (pid,c.trials)

if __name__=='__main__':
    with ProcessPoolExecutor(7) as p:
        for result in p.map(optimize,sys.argv[1:] or list(board('SUM'))):
            print(result,flush=True)
