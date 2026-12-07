import os, time, tempfile
from pathlib import Path
import metadata

d = Path(tempfile.mkdtemp()); f = d / "sermon_info.txt"
metadata.USED = d / "used"
assert metadata.load(f) is None                                  # missing
f.write_text("preacher: Pastor Rice\ntext: Numbers 16 & 17\nday: 21st Sunday after Pentecost A.D. 2026\n")
t, desc, when = metadata.load(f)
assert when is None
assert t == "Pastor Rice on Numbers 16 & 17 - 21st Sunday after Pentecost A.D. 2026", t
assert desc == "Pastor Rice preaching on Numbers chapter 16 & 17.", desc
f.write_text("preacher: P\ntext: John 3:1-17\nday: D\n"); assert metadata.load(f)[1] == "P preaching on John 3:1-17.", metadata.load(f)
f.write_text("Preacher: Pastor Rice\nTEXT: John 1\nday: Advent 1\ndescription: Custom words: here\n")
t, desc, _ = metadata.load(f); assert t == "Pastor Rice on John 1 - Advent 1" and desc == "Custom words: here", (t, desc)
f.write_text("preacher: P\ntext: T\nday: D\ndate: 2026-11-08\n", encoding="utf-8")
assert metadata.load(f)[2].startswith("2026-11-08T12:00:00"), metadata.load(f)
f.write_text("preacher: P\ntext: T\nday: D\ndate: nope\n"); assert metadata.load(f)[2] is None
f.write_text("preacher: Pastor Rice\ntext: Isa 64\nday: Advent \u2013 1\n", encoding="utf-8")   # non-ASCII must read back
assert "\u2013" in metadata.load(f)[0]
f.write_text("preacher: Pastor Rice\n"); assert metadata.load(f) is None   # incomplete
f.write_text("preacher: P\ntext: T\nday: D\n")
old = time.time() - 20 * 86400; os.utime(f, (old, old)); assert metadata.load(f) is None   # stale
os.utime(f, None); metadata.mark_used(f); assert not f.exists() and list(metadata.USED.iterdir())
print("PASS")
