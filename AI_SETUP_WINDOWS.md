# Windows Setup Prompt — Sermon → Podcast Pipeline

**How to use:** clone or download this repo on the Windows PC, open the folder in Claude (Claude Code or the Claude desktop app) and say:

> Read `AI_SETUP_WINDOWS.md` and `AI_SETUP_PROMPT.md`, then configure this repo to run on this Windows PC. Work step by step, run each check, and ask me before anything irreversible, before entering secrets, and before publishing anything.

`AI_SETUP_PROMPT.md` explains what the pipeline does and the Buzzsprout rules. **This file is the Windows-specific setup.** Where they differ, this file wins on anything platform-related.

---

## 0. Rules for Claude

- Use **PowerShell**, not bash. Use `\` paths and quote paths with spaces. Don't use `sed`, `brew`, `/tmp`, `.venv/bin/python`.
- The Python interpreter is `.venv\Scripts\python.exe`. Run everything through it; don't rely on activation.
- **Never type the Buzzsprout token into chat or commit it.** Tell the human to paste it into `.env` themselves (open it in Notepad for them).
- **Never publish an episode public** unless the human says so. Create private drafts only. After any update to a draft episode, re-fetch it and confirm `private: true` (Buzzsprout can silently publish a draft when you edit it).
- Installing software, creating a scheduled task, or changing PATH needs the human's yes first.
- Don't commit or push unless asked. Report what you verified and what you didn't.

## 1. Check what's already installed

```powershell
python --version; py -0p; ffmpeg -version | Select-Object -First 1; winget --version; git --version
```

## 2. Install prerequisites (ask first)

```powershell
winget install -e --id Python.Python.3.12
winget install -e --id Gyan.FFmpeg
winget install -e --id Git.Git        # only if git is missing
```
Close and reopen PowerShell so PATH refreshes, then confirm `py -3.12 --version` and `ffmpeg -version` and `ffprobe -version` all work.

**Python must be 3.12.** `faster-whisper` has no wheels for newer versions (3.13+). Don't use the Microsoft Store Python.

## 3. Create the environment

```powershell
cd <repo folder>
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install faster-whisper "av==15.1.0"
```
`av` **must stay pinned to 15.1.0**; newer versions break faster-whisper (`metadata_errors` error).

Speed: runs on CPU (`int8`) by default. A ~2-hour service takes roughly 15–30 minutes on a typical laptop CPU. Do **not** set up CUDA unless the PC has an NVIDIA GPU and the human wants it. If it does, `WhisperModel(..., device="cuda", compute_type="float16")` in `detect.py` needs cuBLAS/cuDNN DLLs; try only after the CPU path works.

## 4. Known Windows pitfalls — check and fix in the code

The code was written on macOS. Verify each of these and fix with small, minimal edits (show the human the diff):

1. **Text encoding.** Windows defaults to cp1252. Every `open()`, `Path.read_text()`, `Path.write_text()` and `json.dump/load` of text must pass `encoding="utf-8"` (transcripts `*.words.json`, `sermon_info.txt`, `published.json`, `.env`). Search with: `Select-String -Path *.py -Pattern "open\(|read_text|write_text"`. Also set `$env:PYTHONUTF8=1` when running (or add `-X utf8`).
2. **Error text** in `audio.py` says `brew install ffmpeg`; change to `winget install Gyan.FFmpeg`.
3. **Temp-file cleanup.** `aup3.py` / `run_aup3.py` use `TemporaryDirectory()`. On Windows, deleting fails if a handle is still open. Confirm files are closed before the directory exits (they use `with open`, so likely fine). If cleanup errors appear, use `TemporaryDirectory(ignore_cleanup_errors=True)`.
4. **Atomic rename.** Code already uses `os.replace` / `Path.replace` (works on Windows even if the target exists). Don't change it to `rename`.
5. **Locked files.** `sermon_autoedit.py` deletes the original after archiving. If Audacity or OneDrive still holds it, `unlink()` raises `PermissionError`; retry a few times with a short sleep before failing.
6. **Long paths / OneDrive.** Keep the repo out of OneDrive-synced folders (sync locks files). Prefer `C:\SermonAutoEdit`. Output goes to `%USERPROFILE%\SermonsReady` (`Path.home() / "SermonsReady"`), which is fine.
7. **`.aup3` reading** (`aup3.py`) uses `sqlite3` and ffmpeg only, so it should work unchanged; test it on a real project.

## 5. Configure

- `.env` in the repo root (git-ignored) with two lines. The **human** fills in the token:
  ```
  BUZZSPROUT_API_TOKEN=
  BUZZSPROUT_PODCAST_ID=2655806
  ```
  (Token: Buzzsprout → Settings → Developer.)
- `config.py`: `WATCH_DIR` defaults to the repo folder; set it to wherever Audacity saves recordings if different. Leave `PUBLISH_LIVE = False`.
- Audacity on Windows: **File → Export → WAV** (or FLAC) into `WATCH_DIR` for the watcher. If the church only saves `.aup3` projects, use Mode A or `run_aup3.py` (see below).

## 6. Verify (in this order)

```powershell
$env:PYTHONUTF8 = 1
.\.venv\Scripts\python.exe test_metadata.py
.\.venv\Scripts\python.exe test_detect.py
.\.venv\Scripts\python.exe test_publish.py
.\.venv\Scripts\python.exe test_pipeline.py
```
Then a real dry run on a recording (downloads the ~500 MB Whisper model on first use):
```powershell
.\.venv\Scripts\python.exe detect.py "C:\path\to\service.wav"
```
It prints START / CUE / END hits and a CHOSEN start–end. Open the `.words.json` and read the transcript text at both cut points: it should begin with the sermon prayer and end just before "Church of Jesus Christ, what gifts have you brought for your Lord?". For `.aup3` projects:
```powershell
.\.venv\Scripts\python.exe run_aup3.py "C:\path\to\Sermon.aup3"
```
This writes `%USERPROFILE%\SermonsReady\<name>.m4a`. Ask the human to listen to the first 30 seconds and the last 15 seconds.

## 7. Choose how it runs (ask the human)

**Mode A — AI-assisted weekly (recommended to start).** Needs Claude with Gmail, Google Drive and Buzzsprout connectors. Weekly flow is in `AI_SETUP_PROMPT.md` §6: download the `.aup3` from Drive folder **Sermons** → `run_aup3.py` → read the Friday email from `pastorrice@holytrinityrc.com` → create a **private** Buzzsprout draft with the title/description → human reviews and publishes. Nothing else to install.

**Mode B — always-on watcher.**
1. Each Friday put the sermon details in `sermon_info.txt` next to the script:
   ```
   preacher: Pastor Rice
   text: Numbers 19
   day: 24th Sunday after Pentecost A.D. 2026
   ```
2. Run `.\.venv\Scripts\python.exe sermon_autoedit.py` and confirm it works in a console first.
3. To run at logon, create a Scheduled Task (ask first):
   ```powershell
   $a = New-ScheduledTaskAction -Execute "C:\SermonAutoEdit\.venv\Scripts\python.exe" -Argument "sermon_autoedit.py" -WorkingDirectory "C:\SermonAutoEdit"
   $t = New-ScheduledTaskTrigger -AtLogOn
   $s = New-ScheduledTaskSettingsSet -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1) -ExecutionTimeLimit ([TimeSpan]::Zero) -StartWhenAvailable
   Register-ScheduledTask -TaskName "SermonAutoEdit" -Action $a -Trigger $t -Settings $s -Description "HTRC sermon pipeline"
   ```
   Stop/remove: `Unregister-ScheduledTask -TaskName SermonAutoEdit -Confirm:$false`. Set `PYTHONUTF8=1` at machine/user level (`setx PYTHONUTF8 1`) so the task inherits it. Disable sleep while plugged in, or the watcher stops.

## 8. Buzzsprout reminders

See `AI_SETUP_PROMPT.md` §7. Key points: create drafts private; editing a draft can flip it public; set the real Sunday as `published_at` only when the human publishes; set Artist to `HTRC`; PUT audio to the presigned URL with no auth header and no Content-Type.

## 9. Report back

When done, summarize: what was installed, which Windows fixes were needed (with diffs), which tests passed, what was *not* tested (a real upload, long-running watcher), and which mode is set up.
