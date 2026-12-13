"""Rebuild published programs from the saved timelines and verify the scores."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import sys
from cases import Case, entries, BASE, measure, source

def verify(pid):
    e=entries()[pid]
    p,raw,ref=source(pid)
    assert measure(p,raw,strict=True)[:4]==ref[:4]
    c=Case(pid,raw,p,ref)
    try:
        rows=tuple(e['rows'])
        m=measure(p,c.encode(rows,compact=True),strict=True)
        rebuilt=c.encode(rows,m,f'{pid} Sum {sum(m[:3])}',compact=True)
        assert rebuilt==(BASE/e['best']['file']).read_bytes()
        for tag in ('best','loop'):
            if tag not in e:continue
            info=e[tag]
            data=(BASE/info['file']).read_bytes()
            assert hashlib.sha256(data).hexdigest()==info['sha256']
            values=measure(p,data,strict=True)
            assert values[:4]==tuple(info['metrics'][k] for k in ('cost','cycles','area','instructions'))
            assert sum(values[:3])==info['total']<sum(ref[:3])
            if tag=='loop':
                assert measure(p,data,fields=('throughput cycles','throughput outputs'))==tuple(info['metrics'][k] for k in ('throughput cycles','throughput outputs'))
        return pid, sum(m[:3])
    finally:
        c.close()

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Run without -O')
    with ThreadPoolExecutor(3) as pool:
        for pid,total in pool.map(verify,sys.argv[1:] or entries()):
            print(pid,total,'OK',flush=True)
