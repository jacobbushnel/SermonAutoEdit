# SermonAutoEdit

Finds the sermon inside a full church-service recording, cuts it, evens out the
loudness, and uploads it to Buzzsprout as a **private draft** for a human to review and publish.

- What it does and how to run it (any AI or a person): [AI_SETUP_PROMPT.md](AI_SETUP_PROMPT.md)
- Setting it up on a Windows PC: [AI_SETUP_WINDOWS.md](AI_SETUP_WINDOWS.md)
- Settings: [config.py](config.py). Secrets go in a git-ignored `.env` (never commit it).

Quick start (macOS/Linux; use Python 3.12):

```bash
python3.12 -m venv .venv
.venv/bin/pip install faster-whisper "av==15.1.0"
.venv/bin/python run_aup3.py "My Sermon.aup3"      # Audacity project -> ~/SermonsReady/My Sermon.m4a
.venv/bin/python sermon_autoedit.py                # or: watch a folder for WAV/FLAC exports
```

Tests: `for t in test_*.py; do .venv/bin/python $t; done`
