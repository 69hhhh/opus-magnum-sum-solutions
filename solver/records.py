"""Tools for testing edits to public normal-puzzle records with the pinned omsim."""
import ctypes as ct
import json
from pathlib import Path
from struct import pack
import sys
from functools import lru_cache


HERE = Path(__file__).resolve().parent
BASE = HERE.parent
CACHE = HERE/'cache'
CACHE.mkdir(exist_ok=True)
NATIVE = HERE/'build'/('sumsearch.dll' if sys.platform=='win32' else 'libsumsearch.dylib' if sys.platform=='darwin' else 'libsumsearch.so')
import struct
class Reader:
    def __init__(self, data):
        self.data, self.offset = data, 0

    def read(self, fmt):
        value = struct.unpack_from('<' + fmt, self.data, self.offset)
        self.offset += struct.calcsize('<' + fmt)
        return value[0] if len(value) == 1 else value

    def string(self):
        length, shift = 0, 0
        while True:
            value = self.read('B')
            length |= (value & 127) << shift
            if value < 128:
                break
            shift += 7
            if shift > 28:
                raise ValueError('Invalid string length')
        value = self.data[self.offset:self.offset + length].decode('utf-8')
        self.offset += length
        return value


def string(value):
    data = value.encode('utf-8')
    length, prefix = len(data), bytearray()
    while length >= 128:
        prefix.append((length & 127) | 128)
        length >>= 7
    return prefix + bytes([length]) + data


lib = ct.CDLL(str(NATIVE))
pointer, stringp, integer = ct.c_void_p, ct.c_char_p, ct.c_int
binary = [stringp, integer, stringp, integer]
lib.verifier_create_from_bytes.argtypes = binary
lib.verifier_create_from_bytes.restype = pointer
lib.verifier_destroy.argtypes = [pointer]
lib.verifier_destroy.restype = None
lib.verifier_set_cycle_limit.argtypes = [pointer, integer]
lib.verifier_set_cycle_limit.restype = None
lib.verifier_evaluate_metric.argtypes = [pointer, stringp]
lib.verifier_error.argtypes = [pointer]
lib.verifier_error.restype = stringp
lib.expand_tapes.argtypes = binary + [integer, integer, pointer, pointer]
FIELDS = ("cost", "cycles", "area", "instructions", "height", "width*2", "minimum hexagon")
def measure(puzzle, data, limit=150000, fields=FIELDS, strict=False):
    v = lib.verifier_create_from_bytes(puzzle, len(puzzle), data, len(data))
    try:
        lib.verifier_set_cycle_limit(v, limit)
        get = lib.verifier_evaluate_metric
        if get(v, b"cycles") < 0 or get(v, b"overlap") != 0:
            if strict:
                raise ValueError(lib.verifier_error(v) or "overlap")
            return None
        metrics = tuple(get(v, key.encode()) for key in fields)
        if lib.verifier_error(v):
            raise ValueError(lib.verifier_error(v))
        return metrics
    finally:
        lib.verifier_destroy(v)


def score(rec):
    s = rec["score"]
    return (s["cost"], s["cycles"], s["area"], s["instructions"], s["height"],
            2*s["width"] if s["width"] is not None else None, s["boundingHex"])


@lru_cache(None)
def board(cat):
    if cat!='SUM': raise ValueError(cat)
    return {e['id']:e['comparison']['record'] for e in entries().values()}

@lru_cache(None)
def entries():
    return {e['id']:e for e in json.loads((BASE/'verification.json').read_bytes())['results']}

class Machine:
    def __init__(self, puzzle, raw):
        self.puzzle = puzzle
        r = Reader(raw)
        if r.read("i") != 7:
            raise ValueError("version")
        self.pid, self.name = r.string(), r.string()
        for _ in range(r.read("i")):
            r.read("ii")
        self.count = r.read("i")
        self.parts = []
        self.arms = []
        self.chunks = []
        start = r.offset
        for _ in range(self.count):
            part = r.string()
            fields = r.read("Biiiii")
            self.parts.append((part, *fields[1:]))
            if part.startswith("arm") or part in ("piston", "baron"):
                self.arms.append(len(self.parts)-1)
                self.chunks.append(raw[start:r.offset])
            n = r.read("i")
            r.offset += 5*n
            if part.startswith("arm") or part in ("piston", "baron"):
                start = r.offset
            if part == "track":
                n = r.read("i")
                r.offset += 8*n
            if part == "pipe":
                raise ValueError("unsupported production puzzle")
            r.read("i")
        if r.offset != len(raw):
            raise ValueError("format mismatch")
        self.chunks.append(raw[start:])
        count, stride = len(self.arms), 100000
        buf = ct.create_string_buffer(count*stride)
        starts = (integer * count)()
        period = lib.expand_tapes(puzzle, len(puzzle), raw, len(raw), count, stride, buf, starts)
        if period < 1:
            raise ValueError("cannot decode tapes")
        self.period = period
        self.rows = tuple((t, buf[j*stride:j*stride+period].decode("ascii")) for j,t in enumerate(starts))
        self.header = pack("<i", 7) + string(self.pid)

    def unroll(self, cycles):
        return tuple((0, ("."*t + row * (cycles//self.period+1))[:cycles]) for t,row in self.rows)

    def encode(self, rows, name="Search", metrics=None):
        data = [self.header, string(name)]
        if metrics:
            g,c,a,i = metrics[:4]
            data.append(pack("<9i", 4,0,c,1,g,2,a,3,i))
        else:
            data.append(pack("<i", 0))
        data.append(pack("<i", self.count))
        if len(rows) != len(self.arms):
            raise ValueError("arm count")
        # Keep the global period, even when deletion creates a leading/trailing rest.
        p = max(len(row) for t,row in rows)
        for chunk,(t,row) in zip(self.chunks, rows):
            data.append(chunk)
            actions = [pack("<iB", k, ord(ch)) for k,ch in enumerate(row,t) if ch != "."]
            if row.startswith("."):
                actions.insert(0,pack("<iB", t, ord("O")))
            if len(row)==p and row.endswith(".") and len(row)>1:
                actions.append(pack("<iB", t+p-1, ord("O")))
            data.append(pack("<i", len(actions)))
            data.extend(actions)
        data.append(self.chunks[-1])
        return b"".join(data)
