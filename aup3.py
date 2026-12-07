"""Read raw audio out of an Audacity .aup3 project (no Audacity needed).

An .aup3 file is a SQLite database. Samples live in the `sampleblocks` table;
the `project` table holds a compact binary form of the project XML that says
which blocks belong to which track, in what order, and at what sample rate.
We read that instead of guessing, and refuse anything we can't read exactly:
a project that was edited (cuts, extra clips, offsets) or isn't plain float32
mono/stereo. For those, export WAV from Audacity and use the folder watcher.

  python3 aup3.py "All Saints Robert Rice.aup3" out_mono16k.wav
"""
import sqlite3
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

FLOAT32 = 262159          # Audacity's sample format id for 32-bit float


def _names(d: bytes) -> dict:
    out, i = {}, 2                              # first 2 bytes: char size marker
    while i < len(d):
        nid, ln = struct.unpack_from("<HH", d, i + 1)   # d[i] == 15 (name tag)
        out[nid] = d[i + 5:i + 5 + ln].decode("utf-16le")
        i += 5 + ln
    return out


# tag -> (struct format after the 2-byte name id, size)
_NUM = {4: "<i", 6: "<i", 7: "<q", 8: "<I", 9: "<fI", 10: "<dI"}


def _parse(doc: bytes, nm: dict) -> dict:
    """Decode the binary project XML into {name, attrs, kids} elements."""
    i, stack, root = 0, [], None
    while i < len(doc):
        tag = doc[i]
        i += 1
        if tag == 1:                                        # start element
            (n,) = struct.unpack_from("<H", doc, i)
            i += 2
            el = {"name": nm[n], "attrs": {}, "kids": []}
            (stack[-1]["kids"] if stack else []).append(el)
            root = root or el
            stack.append(el)
        elif tag == 2:                                      # end element
            i += 2
            stack.pop()
        elif tag == 3:                                      # string attribute
            n, ln = struct.unpack_from("<HI", doc, i)
            stack[-1]["attrs"][nm[n]] = doc[i + 6:i + 6 + ln].decode("utf-16le")
            i += 6 + ln
        elif tag == 5:                                      # bool attribute
            n, v = struct.unpack_from("<HB", doc, i)
            stack[-1]["attrs"][nm[n]] = bool(v)
            i += 3
        elif tag in _NUM:                                   # numeric attribute
            fmt = _NUM[tag]
            n, = struct.unpack_from("<H", doc, i)
            v = struct.unpack_from(fmt, doc, i + 2)[0]
            stack[-1]["attrs"][nm[n]] = v
            i += 2 + struct.calcsize(fmt)
        elif tag in (11, 12):                               # data / raw text
            (ln,) = struct.unpack_from("<I", doc, i)
            i += 4 + ln
        else:
            raise RuntimeError(f"unreadable project document (tag {tag})")
    return root


def _tracks(db) -> list[dict]:
    """[{rate, blocks:[blockid,...]}] per channel, or RuntimeError if the
    project isn't an unedited recording we can read exactly."""
    dct, doc = db.execute("select dict, doc from project").fetchone()
    root = _parse(doc, _names(dct))
    wt = [k for k in root["kids"] if k["name"] == "wavetrack"]
    if not 1 <= len(wt) <= 2:
        raise RuntimeError(f"{len(wt)} audio tracks; only mono or stereo recordings "
                           "are supported - export WAV from Audacity instead")
    tracks = []
    for t in wt:
        clips = [c for c in t["kids"] if c["name"] == "waveclip"]
        if len(clips) != 1:
            raise RuntimeError("project has been edited (split clips); "
                               "export WAV from Audacity instead")
        c = clips[0]
        a = c["attrs"]
        if a.get("offset") or a.get("trimLeft") or a.get("trimRight"):
            raise RuntimeError("project has been edited (offset/trim); "
                               "export WAV from Audacity instead")
        seq = next(k for k in c["kids"] if k["name"] == "sequence")
        if seq["attrs"].get("sampleformat") != FLOAT32:
            raise RuntimeError("project is not 32-bit float audio")
        pos, ids = 0, []
        for b in seq["kids"]:
            if b["name"] != "waveblock":
                continue
            if b["attrs"]["start"] != pos:
                raise RuntimeError("project has gaps or reordered blocks (edited); "
                                   "export WAV from Audacity instead")
            pos += b["attrs"]["length"]
            ids.append(b["attrs"]["blockid"])
        tracks.append({"rate": int(t["attrs"]["rate"]), "n": pos, "blocks": ids})
    if len({(t["rate"], t["n"]) for t in tracks}) != 1:
        raise RuntimeError("left and right tracks differ in length or rate")
    return tracks


def to_mono_wav(aup3: Path, out: Path, out_rate: int = 16000) -> None:
    db = sqlite3.connect(f"file:{aup3}?mode=ro&immutable=1", uri=True)
    tracks = _tracks(db)
    rate = tracks[0]["rate"]
    with tempfile.TemporaryDirectory() as td:
        cmd = ["ffmpeg", "-y", "-v", "error"]
        for k, t in enumerate(tracks):
            p = Path(td) / f"ch{k}.f32"
            with open(p, "wb") as f:
                for bid in t["blocks"]:
                    f.write(db.execute("select samples from sampleblocks where blockid=?",
                                       (bid,)).fetchone()[0])
            cmd += ["-f", "f32le", "-ar", str(rate), "-ac", "1", "-i", str(p)]
        if len(tracks) == 2:
            cmd += ["-filter_complex", "[0][1]amerge=inputs=2,pan=mono|c0=0.5*c0+0.5*c1"]
        cmd += ["-ar", str(out_rate), str(out)]
        subprocess.run(cmd, check=True)
    db.close()


if __name__ == "__main__":
    to_mono_wav(Path(sys.argv[1]), Path(sys.argv[2]))
