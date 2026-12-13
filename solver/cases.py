"""Finite-horizon Sum search on public leaderboard machines."""
from pathlib import Path
from functools import lru_cache
import ctypes as ct
import json
import sys
import time
from struct import pack
from urllib.request import urlopen

HERE = Path(__file__).resolve().parent
import hashlib
from records import BASE, CACHE, lib, entries, Reader, board, score, measure, string
OUT = HERE / 'results'
OUT.mkdir(exist_ok=True)
fast = lib
P, B, I = ct.c_void_p, ct.c_char_p, ct.c_int
fast.open_case.argtypes = [B,I,B,I,I,I,P]
fast.open_case.restype = P
fast.release_case.argtypes = [P]
fast.release_case.restype = None
fast.evaluate.argtypes = [P,B,I,I,P]
API = 'https://zlbb.faendir.com/om'

def get(url):
    for attempt in range(4):
        try:
            with urlopen(url,timeout=15) as resp:
                return resp.read()
        except OSError:
            if attempt==3:
                raise
            time.sleep(1+attempt*2)

def source(pid):
    if pid not in entries() and pid.isalnum():
        puzzle=(HERE/'inputs'/(pid+'.puzzle')).read_bytes()
        raw=(HERE/'inputs'/(pid+'.solution')).read_bytes()
        return puzzle,raw,measure(puzzle,raw,strict=True)
    e=entries()[pid]
    rec=e['comparison']['record']
    def fetch(ext,url,sha):
        path=CACHE/(pid+ext)
        raw=path.read_bytes() if path.exists() else get(url)
        if hashlib.sha256(raw).hexdigest()!=sha:
            raise ValueError(f'Unexpected bytes for {path}')
        if not path.exists():path.write_bytes(raw)
        return raw
    puzzle=fetch('.puzzle',e['comparison']['puzzle_url'],e['puzzle_sha256'])
    raw=fetch('.seed',rec['solution'],e['seed_sha256'])
    return puzzle,raw,score(rec)

def compact_tape(row):
    """Replace exact repeats by game repeat instructions, preserving absolute offsets."""
    actions=tuple((i,ch) for i,ch in enumerate(row) if ch!='.')
    n=len(actions)
    @lru_cache(None)
    def cover(a):
        # After a repeat block, the next explicit action begins a new template.
        best=actions[a:]
        for b in range(a+2,(a+n)//2+1):
            width=actions[b-1][0]-actions[a][0]+1
            block=row[actions[a][0]:actions[a][0]+width]
            marks=[]
            for t in range(b,n-(b-a)+1,b-a):
                start=actions[t][0]
                if not row.startswith(block,start):
                    break
                marks.append((start,'C'))
                choice=actions[a:b]+tuple(marks)+cover(t+b-a)
                if len(choice)<len(best):
                    best=choice
        return best
    return cover(0)+((actions[-1][0]+1 if actions else 0,'B'),)

class Case:
    ctx=None
    def __init__(self,pid,raw=None,puzzle=None,ref=None):
        if raw is None:
            puzzle,raw,ref=source(pid)
        self.pid,self.raw,self.puzzle,self.ref=pid,raw,puzzle,ref
        self.n=ref[1]
        r=Reader(raw)
        assert r.read('i')==7 and r.string()==pid
        self.name=r.string()
        for _ in range(r.read('i')): r.read('ii')
        self.parts=[]
        self.arms=[]
        for i in range(r.read('i')):
            start=r.offset
            kind=r.string()
            fields=r.read('Biiiii')
            assert kind!='pipe' and fields[0]==1
            head=raw[start:r.offset]
            n=r.read('i')
            r.offset+=5*n
            if kind=='track':
                k=r.read('i')
                r.offset+=8*k
            armid=r.read('i')
            if kind.startswith('arm') or kind in ('piston','baron','ravari'):
                self.parts.append((head,armid))
                self.arms.append((kind,*fields[1:]))
            else:
                self.parts.append(raw[start:r.offset])
        assert r.offset==len(raw)
        self.k=len(self.arms)
        buf=ct.create_string_buffer(self.n*self.k)
        self.ctx=fast.open_case(puzzle,len(puzzle),raw,len(raw),self.k,self.n,buf)
        if not self.ctx: raise ValueError('cannot load '+pid)
        self.rows=tuple(buf.raw[i:i+self.n].decode() for i in range(0,len(buf.raw),self.n))
        self.trials=0
        assert self.run(self.rows)==ref[1:3], (pid,ref,self.run(self.rows))
        assert measure(puzzle,self.encode(self.rows),self.n)[:3]==ref[:3],pid

    def close(self):
        if self.ctx:
            fast.release_case(self.ctx)
            self.ctx=None

    def run(self,rows,extra=0):
        self.trials+=1
        tape=''.join(rows).encode()
        length=len(rows[0])
        assert len(tape)==length*self.k and len(rows)==self.k
        vals=(I*2)()
        ok=fast.evaluate(self.ctx,tape,length,length+extra,vals)
        return tuple(vals) if ok==1 else None

    def encode(self,rows,metrics=None,name=None,compact=False):
        buf=[pack('<i',7),string(self.pid),string(name or self.pid+' Sum')]
        if metrics:
            g,c,a,i=metrics[:4]
            buf.append(pack('<9i',4,0,c,1,g,2,a,3,i))
        else: buf.append(pack('<i',0))
        buf.append(pack('<i',len(self.parts)))
        it=iter(rows)
        for part in self.parts:
            if isinstance(part,bytes):
                buf.append(part)
            else:
                head,armid=part
                row=next(it).rstrip('.')
                encoded=compact_tape(row) if compact else enumerate(row+'B')
                instructions=[pack('<iB',i,ord(c)) for i,c in encoded if c!='.']
                buf.extend((head,pack('<i',len(instructions)),*instructions,pack('<i',armid)))
        return b''.join(buf)

    def save(self,rows,where,note):
        m=measure(self.puzzle,self.encode(rows),self.n+8,strict=True)
        assert sum(m[:3])<sum(self.ref[:3])
        data=self.encode(rows,m,self.pid+' Sum '+str(sum(m[:3])))
        target=OUT/(self.pid+'-'+str(sum(m[:3]))+'-'+where)
        target.with_suffix('.solution').write_bytes(data)
        target.with_suffix('.json').write_text(json.dumps(dict(pid=self.pid,ref=self.ref,metrics=m,
            note=note,rows=rows),indent=2))
        print('GAIN',self.pid,self.ref[:3],'=>',m[:3],sum(self.ref[:3])-sum(m[:3]),note,flush=True)
        return m

if __name__=='__main__':
    for pid in sys.argv[1:] or board('SUM'):
        try:
            c=Case(pid)
            if len(sys.argv)>1:
                print(pid,c.name,c.ref)
                for a,r in zip(c.arms,c.rows): print(a,r)
            c.close()
        except Exception as exc:
            print('FAIL',pid,repr(exc))
