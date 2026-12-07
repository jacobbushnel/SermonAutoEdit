"""aup3.py honours the project's sample rate and refuses edited projects.
Builds tiny fake .aup3 files (SQLite + Audacity's binary project document)."""
import math, sqlite3, struct, tempfile, wave
from pathlib import Path
import aup3

NAMES = ["project", "wavetrack", "waveclip", "sequence", "waveblock", "channel", "rate",
         "offset", "trimLeft", "trimRight", "sampleformat", "start", "length", "blockid"]
ID = {n: i for i, n in enumerate(NAMES)}
u = lambda s: s.encode("utf-16le")


def start(n): return b"\x01" + struct.pack("<H", ID[n])
def end(n): return b"\x02" + struct.pack("<H", ID[n])
def num(n, v): return b"\x08" + struct.pack("<HI", ID[n], v)               # size_t attribute
def dbl(n, v): return b"\x0a" + struct.pack("<HdI", ID[n], v, 0)           # double attribute


def project(rate, nblocks, blocklen, offset=0.0, gap=False):
    d = b"\x00\x02" + b"".join(b"\x0f" + struct.pack("<HH", i, len(u(n))) + u(n)
                               for n, i in ID.items())
    doc = start("project")
    for ch in (0, 1):
        doc += start("wavetrack") + num("channel", ch) + dbl("rate", rate)
        doc += start("waveclip") + dbl("offset", offset) + dbl("trimLeft", 0.0) + dbl("trimRight", 0.0)
        doc += start("sequence") + num("sampleformat", aup3.FLOAT32)
        for b in range(nblocks):
            pos = b * blocklen + (5 if gap and b == 1 else 0)
            doc += (start("waveblock") + num("start", pos) + num("length", blocklen)
                    + num("blockid", 1 + 2 * b + ch) + end("waveblock"))
        doc += end("sequence") + end("waveclip") + end("wavetrack")
    return d, doc + end("project")


def make(path, rate, **kw):
    blocklen, nblocks = rate // 2, 2                      # exactly 1 second per channel
    d, doc = project(rate, nblocks, blocklen, **kw)
    db = sqlite3.connect(path)
    db.execute("create table project(id integer primary key, dict blob, doc blob)")
    db.execute("create table sampleblocks(blockid integer primary key, samples blob)")
    db.execute("insert into project values (1, ?, ?)", (d, doc))
    for bid in range(1, 2 * nblocks + 1):
        b = (bid - 1) // 2
        s = [math.sin(2 * math.pi * 440 * (b * blocklen + i) / rate) for i in range(blocklen)]
        db.execute("insert into sampleblocks values (?, ?)", (bid, struct.pack(f"<{blocklen}f", *s)))
    db.commit(); db.close()


tmp = Path(tempfile.mkdtemp())
for rate in (44100, 48000):                  # a 48 kHz project must still last exactly 1 s
    make(tmp / f"{rate}.aup3", rate)
    aup3.to_mono_wav(tmp / f"{rate}.aup3", tmp / f"{rate}.wav", out_rate=16000)
    with wave.open(str(tmp / f"{rate}.wav")) as w:
        secs = w.getnframes() / w.getframerate()
    assert abs(secs - 1.0) < 0.02, (rate, secs)

for name, kw in (("offset", {"offset": 1.0}), ("gap", {"gap": True})):
    make(tmp / f"{name}.aup3", 44100, **kw)
    try:
        aup3.to_mono_wav(tmp / f"{name}.aup3", tmp / f"{name}.wav")
        raise SystemExit(f"{name}: edited project was not refused")
    except RuntimeError as e:
        assert "edited" in str(e), e
print("PASS")
