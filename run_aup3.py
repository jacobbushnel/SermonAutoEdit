"""Turn an Audacity .aup3 project into the finished sermon file.

  .venv/bin/python run_aup3.py "1st Sunday in Advent Pastor Rice.aup3"

Extracts the audio (see aup3.py for assumptions), finds the sermon with
detect.py, cuts it, normalises loudness, and writes <name>.m4a to OUTPUT_DIR.
Does NOT upload; prints the cut points so they can be checked.
"""
import sys
import tempfile
from pathlib import Path

import aup3
import audio
import config
import detect


def main(project: Path) -> Path:
    config.OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as td:
        wav = Path(td) / (project.stem + ".wav")
        aup3.to_mono_wav(project, wav, out_rate=44100)
        dur = audio.duration(wav)
        cached = config.OUTPUT_DIR / (project.stem + ".words.json")
        if cached.exists() and cached.stat().st_mtime > project.stat().st_mtime:
            # reuse an earlier transcript of this same project (skips ~20 min)
            (wav.with_suffix(wav.suffix + ".words.json")).write_bytes(cached.read_bytes())
            print("reusing saved transcript", flush=True)
        try:
            start, end = detect.find_sermon_bounds(wav, dur)
        finally:   # keep the transcript even when detection fails, for debugging
            side = wav.with_suffix(wav.suffix + ".words.json")
            if side.exists():
                (config.OUTPUT_DIR / (project.stem + ".words.json")).write_bytes(side.read_bytes())
        print(f"{project.name}: {dur/60:.1f} min total, sermon {start:.1f}s -> {end:.1f}s "
              f"({(end-start)/60:.1f} min)", flush=True)
        out = config.OUTPUT_DIR / (project.stem + "." + config.OUTPUT_FORMAT)
        tmp = out.with_name(out.stem + ".part" + out.suffix)
        audio.trim(wav, tmp, start, end)
        tmp.replace(out)
    print("wrote", out)
    return out


if __name__ == "__main__":
    main(Path(sys.argv[1]))
