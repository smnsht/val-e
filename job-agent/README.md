# job-agent

Watches a folder for job XML files saved by the `linkedin-job-saver` browser extension, stores each one in SQLite, and scores new jobs with Gemini using the utility function in `../utility.md`.

## Setup

```
pip install -r requirements.txt
```

Copy `.env.example` to `.env` and put your Gemini API key in it:

```
GEMINI_API_KEY=your-key-here
```

## Run

```
python -u watcher.py
```

(`-u` disables output buffering so `[NEW]`/`[SKIP]` lines print immediately — without it, output can appear to hang.)

Leave it running; it reacts to new files as the extension saves them, and also processes any backlog already sitting in the folder on startup.

### Optional arguments

| Flag | Default | Purpose |
|---|---|---|
| `--folder` | `~/Downloads/LinkedInJobs` | Folder to watch (must match the extension's save location) |
| `--db` | `job-agent/jobs.db` | SQLite database file |

Example: `python -u watcher.py --folder D:\Jobs --db D:\Jobs\jobs.db`

## Folders and files

- `<folder>/*.xml` — incoming files from the extension, not yet processed
- `<folder>/processed/` — files moved here once handled (parsed, stored, and — if the Gemini call succeeded — scored)
- `job-agent/jobs.db` — SQLite database, one row per `job_id`, columns include the scraped fields plus `gemini_status`, `utility_score`, `recommendation`, `gemini_response` (full raw JSON)

## Known limitation

If a Gemini call fails (bad key, network issue, malformed response), the job stays in the DB with `gemini_status = 'pending'` and is not automatically retried — re-saving the same job from LinkedIn will just print `[SKIP]` since the row already exists.
