# wall-e-eve

A two-part personal job-search pipeline, named after the pair of robots from *WALL-E*: one collects, the other judges.

- **[val-e/](val-e/)** — the collector. An MS Edge (Manifest V3) browser extension that adds a "Save to XML" button to LinkedIn job listings, scraping title, company, location/posting info, and the full "About the job" / "About the company" text into an XML file per job.
- **[eve/](eve/)** — the judge. A Python watcher that picks up those XML files, stores them in SQLite (deduped by job ID), and scores new ones against a personal career-fit utility function via the Gemini API, printing a verdict (`APPLY` / `STRETCH` / `REJECT`) to the console.

## How it fits together

```
LinkedIn job page
      │  click "Save to XML"
      ▼
val-e (browser extension)
      │  writes <jobId>.xml
      ▼
~/Downloads/LinkedInJobs/
      │  watched by
      ▼
eve (Python watcher)
      │  parse → store in SQLite → score with Gemini
      ▼
console output + jobs.db
```

## Getting started

1. Load `val-e/` as an unpacked extension in Edge — see [val-e/README.md](val-e/README.md).
2. Set up and run the watcher — see [eve/README.md](eve/README.md).
3. The scoring prompt (career-fit criteria, weights, decision thresholds) lives in [utility.md](utility.md) and is mirrored in `eve/gemini_client.py`.

## Requirements

- MS Edge (or any Chromium browser) with developer mode enabled, for `val-e`
- Python 3.13+ and a [Gemini API key](https://aistudio.google.com/apikey), for `eve`
