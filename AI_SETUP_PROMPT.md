# AI Setup & Operations Prompt — Sermon → Podcast Pipeline

**How to use:** open this repo in any AI coding agent (Claude Code, Codex, Cursor, etc.) and say:
*"Read AI_SETUP_PROMPT.md and set this up for me. Ask before anything irreversible."*
A human can also follow it as a runbook.

---

## 1. Goal

Holy Trinity Reformed Church (HTRC) records its Sunday service in Audacity. Each week:

1. Find the **sermon** inside the full service recording.
2. Cut it, even out the loudness, export `.m4a`.
3. Upload to Buzzsprout (podcast id `2655806`, "Holy Trinity Reformed Church") with a title and description built from the pastor's Friday announcement email.
4. A **human reviews and publishes**. The AI never publishes without being told to.

## 2. Hard rules for the AI

- **Never make an episode public unless the human says so in that conversation.** Create episodes as private drafts.
- Never put credentials in chat, commits or logs. The Buzzsprout token lives in `.env` (git-ignored) as `BUZZSPROUT_API_TOKEN` and `BUZZSPROUT_PODCAST_ID`.
- Don't commit or push unless asked. Don't delete originals: the pipeline archives them to `originals.zip` or moves failures to `failed/`.
- Report what you did and what you did *not* verify. Cuts are verified from transcript text only unless a human has listened.

## 3. Weekly inputs

| Input | Where | Notes |
|---|---|---|
| Announcement email | Gmail, from `pastorrice@holytrinityrc.com`, subject `HTRC Weekly Email and M.D.YY Bulletin`, sent ~Friday | Contains a "Sunday Sermon" section and a bulletin PDF attachment |
| Recording | Audacity project `.aup3` (or exported WAV/FLAC), uploaded to the Google Drive folder **Sermons** | `.aup3` is not audio; `aup3.py` reads its SQLite sample blocks directly, using the project's real sample rate. It **refuses edited projects** (cuts, offsets, extra clips) with a clear error; for those, export WAV from Audacity instead |

### Reading the email
- **Preacher:** almost always "Pastor Rice" (Pastor Robert "Rob" Rice). Use the name as written if someone else preaches.
- **Sermon text:** the sentence after "Sunday Sermon" (e.g. "Numbers 19", "Hebrews 12:1-24", "Isaiah 64"). The *supplemental texts* line is **not** the sermon text.
- **Lectionary day:** the bulletin attachment filename encodes it, e.g. `HTRC - 11_8_26 - 24SAP.pdf` → "24th Sunday after Pentecost"; `FSA` → "1st Sunday in Advent". Special days follow the email's wording (e.g. "All Saints Sunday"). The week of Nov 22 is Christ the King.
- **Which Sunday:** the email is dated the Friday *before* the service. The Sunday = the M.D.YY in the subject. Recording file dates are unreliable (they reflect copy time).

### Title and description
```
Title:       {Preacher} on {Sermon text} - {Lectionary day} A.D. {Year}
             Pastor Rice on Numbers 16 & 17 - 21st Sunday after Pentecost A.D. 2026
Description: {Preacher} preaching on {text}.
             Pastor Rice preaching on Numbers chapter 16 & 17.
```
Optional `date: YYYY-MM-DD` in `sermon_info.txt` sets the episode date (noon local time). The Artist is set from `ARTIST` in `config.py` (`HTRC`). Add the word "chapter" only for whole-chapter references; leave verse ranges alone ("Hebrews 12:1-24"). Templates are in `config.py`; logic is in `metadata.py`.

## 4. Where the sermon starts and ends

- **Start:** right after the congregation's response "Praise and honor to You, Lord Jesus Christ". It is sometimes **sung**, sometimes **spoken**. The pastor's spoken cue "The Gospel of Christ" precedes it. Whisper often drops sung lyrics but catches the cue.
- **End:** right before "Church of Jesus Christ, what gifts have you brought for your Lord?"
- Detection: faster-whisper transcript → fuzzy phrase matching (`detect.py`), VAD to find the first spoken word after a song. Fallback: start after the last long (≥90 s) music block before the end phrase. Anything over 50 minutes (`MAX_SERMON_SECONDS`) is rejected as a mis-detected start.
- **Known trap:** on Advent Sunday the pastor announces the liturgy change early ("I will not be singing the Gospel of Christ…"), which looks like the start cue. The 50-minute cap and music-block fallback handle it.
- Whisper hallucinates "Thank you." over music; `detect.real_words` filters it.
- Always print the transcript text at both cut points and sanity-check it: it should start with the sermon prayer or text and end just before the offering line. Recommend the human listen to the first 30 s before publishing.

## 5. Setup on a new computer (macOS)

```bash
brew install ffmpeg python@3.12          # Python 3.12 needed: faster-whisper has no wheels for 3.13+/3.15
cd <repo>
/opt/homebrew/bin/python3.12 -m venv .venv
.venv/bin/pip install faster-whisper "av==15.1.0"   # av must stay pinned: av 19 breaks faster-whisper
cp .env.example .env 2>/dev/null || touch .env      # then add the two Buzzsprout values below
```
`.env`:
```
BUZZSPROUT_API_TOKEN=...        # Buzzsprout → Settings → Developer
BUZZSPROUT_PODCAST_ID=2655806
```
First run downloads the Whisper `small.en` model (~500 MB). Transcribing a ~2 hour service takes roughly 10–15 minutes on Apple Silicon (CPU, int8).

Verify:
```bash
.venv/bin/python -m pytest -q test_detect.py test_metadata.py test_publish.py test_pipeline.py   # or run each file directly
.venv/bin/python detect.py "path/to/recording.wav"     # dry run: prints START/CUE/END hits and CHOSEN
```

## 6. Two ways to run it — pick one with the human

### Mode A — AI-assisted weekly (what HTRC uses now)
Connectors needed: Gmail, Google Drive, Buzzsprout.
1. Human uploads the `.aup3` to Drive → **Sermons**.
2. Human says "grab the latest sermon and add it to Buzzsprout".
3. AI: download from Drive → `run_aup3.py "<file>.aup3"` (writes `~/SermonsReady/<name>.m4a` and a `.words.json` transcript, and prints cut points) → verify boundaries → read the Friday email → create **private** Buzzsprout episode with the title/description → upload audio → report.
4. Human reviews and publishes.

### Mode B — Fully local, no AI
- Audacity must export **WAV or FLAC** (not `.aup3`) into the watched folder (`WATCH_DIR` in `config.py`).
- Each Friday, copy the sermon details into `sermon_info.txt` in that folder:
  ```
  preacher: Pastor Rice
  text: Numbers 19
  day: 24th Sunday after Pentecost A.D. 2026
  ```
  (an optional `description:` line overrides the default; files older than 8 days are ignored).
- Run `.venv/bin/python sermon_autoedit.py` (loop: wait for stable file → detect → trim/normalize → upload private draft → archive original → move `sermon_info.txt` to `used_info/`). To keep it always on, install a launchd agent (`~/Library/LaunchAgents/`, `RunAtLoad` + `KeepAlive`, `WorkingDirectory` = repo, `ProgramArguments` = `.venv/bin/python sermon_autoedit.py`). Set `PUBLISH_LIVE = False` in `config.py` (default).
- Optional: a scheduled AI task on Fridays can write `sermon_info.txt` from the email.

## 7. Buzzsprout gotchas (learned the hard way)

- **Editing a private episode can make it public.** Setting `published_at` to a past date, or even changing `artist`, flipped a private draft to public and reset its date. After *any* update to a draft, re-fetch it and confirm `private: true`. When you must edit a draft, send `private: true` with the same call.
- New drafts get a `published_at` of "now"; set the real Sunday date at publish time so the feed sorts correctly.
- The **Artist** field defaults to the account holder's first name. Set it per episode (`HTRC`) or change the podcast-level default in Buzzsprout settings.
- Upload flow: create episode (needs a unique `request_id`) → start upload (filename, content type `audio/mp4`, byte size) → `PUT` the raw bytes to the presigned URL with **no auth header and no Content-Type** → complete the upload → poll processing status until `audio_processed: true`.
- Cannot delete episodes through the API/connector; the human deletes in the Buzzsprout dashboard.
- Output spec: AAC `.m4a`, mono, 96 kbps, two-pass `loudnorm` to −16 LUFS, 80 Hz high-pass, `+faststart`.

## 8. Troubleshooting

| Symptom | Cause / fix |
|---|---|
| `no start anchor found` | Transcript lacks the cue. Open `<name>.words.json`, search around the offering line for the sermon prayer, confirm; the music-block fallback should catch it; otherwise set the start manually and trim with `audio.trim`. |
| Cut is >50 min | Mis-detected start; see Advent trap above. |
| Cut starts on a sung line | Re-run; VAD refinement (`REFINE_WINDOW_SECONDS`) should land on the first spoken word. |
| `open() got an unexpected keyword argument 'metadata_errors'` | `av` too new: `pip install "av==15.1.0"`. |
| `pip install faster-whisper` fails | Wrong Python; use 3.12. |
| Loudnorm JSON "Extra data" | Already fixed in `audio.py`; ensure repo is current. |

## 9. Files

`config.py` settings · `detect.py` boundary detection · `audio.py` trim/normalize · `aup3.py` Audacity project reader · `run_aup3.py` one-shot `.aup3` → `.m4a` · `publish.py` Buzzsprout uploader (ledger `published.json`) · `metadata.py` title/description · `sermon_autoedit.py` folder watcher · `test_*.py` tests.

## 10. Open items for whoever takes over

- Decide Mode A vs Mode B and finish that mode's setup (launchd, notifications).
- The archive zip is re-verified in full each run; it slows as it grows. Consider one zip per year.
- Recording date should be captured (add it to the Audacity file name) so ordering never depends on emails.
