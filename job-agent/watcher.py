import argparse
import time
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

from watchdog.events import FileSystemEventHandler
from watchdog.observers import Observer

import db
import gemini_client


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def read_xml_with_retry(path: Path, attempts: int = 5, delay: float = 0.3):
    last_err = None
    for _ in range(attempts):
        try:
            return ET.parse(path).getroot()
        except ET.ParseError as e:
            last_err = e
            time.sleep(delay)
    raise last_err


def parse_job_xml(path: Path) -> dict:
    root = read_xml_with_retry(path)

    def text(tag: str) -> str:
        el = root.find(tag)
        return (el.text or "").strip() if el is not None else ""

    return {
        "job_id": text("jobId"),
        "url": text("url"),
        "title": text("title"),
        "company_name": text("companyName"),
        "posting_info": text("postingInfo"),
        "hirer_status": text("hirerStatus"),
        "about_job": text("aboutJob"),
        "about_company": text("aboutCompany"),
        "saved_at": text("savedAt"),
    }


def print_existing(row) -> None:
    print(f"[SKIP] {row['job_id']} already in database")
    print(f"  Title:   {row['title']}")
    print(f"  Company: {row['company_name']}")
    print(f"  URL:     {row['url']}")
    if row["gemini_status"] == "done":
        print(f"  Gemini:  {row['recommendation']} (score={row['utility_score']})")
    else:
        print(f"  Gemini:  {row['gemini_status']}")


def print_new(job: dict) -> None:
    print(f"[NEW] {job['job_id']} parsed and stored")
    print(f"  Title:   {job['title']}")
    print(f"  Company: {job['company_name']}")
    print(f"  Posting: {job['posting_info']}")
    print(f"  Hirer:   {job['hirer_status']}")
    print(f"  URL:     {job['url']}")


def move_to_processed(path: Path, processed_dir: Path) -> None:
    processed_dir.mkdir(exist_ok=True)
    dest = processed_dir / path.name
    if dest.exists():
        dest.unlink()
    path.replace(dest)


def process_file(path: Path, conn, processed_dir: Path) -> None:
    job_id = path.stem
    existing = db.get_job(conn, job_id)

    if existing:
        print_existing(existing)
    else:
        try:
            job = parse_job_xml(path)
        except ET.ParseError as e:
            print(f"[ERROR] could not parse {path.name}: {e}")
            return

        if not job["job_id"]:
            job["job_id"] = job_id

        db.insert_job(conn, job, now_iso())
        print_new(job)

        requested_at = now_iso()
        try:
            result = gemini_client.evaluate(job)
        except Exception as e:
            # Never let a Gemini/network failure escape: an uncaught exception
            # here runs on watchdog's dispatch thread and would silently kill
            # all future file-change events until the script is restarted.
            print(f"  Gemini:  ERROR - {e}")
        else:
            db.save_gemini_result(
                conn,
                job["job_id"],
                result["utility_score"],
                result["recommendation"],
                result["raw_response"],
                requested_at,
                now_iso(),
            )
            print(f"  Gemini:  {result['recommendation']} (score={result['utility_score']})")

    print("-" * 70)
    move_to_processed(path, processed_dir)


class XmlHandler(FileSystemEventHandler):
    def __init__(self, conn, processed_dir: Path):
        self.conn = conn
        self.processed_dir = processed_dir

    def _handle(self, path: Path) -> None:
        if path.suffix.lower() != ".xml":
            return
        if self.processed_dir in path.parents:
            return
        time.sleep(0.2)  # let the write finish flushing to disk
        if path.exists():
            process_file(path, self.conn, self.processed_dir)

    def on_created(self, event):
        if event.is_directory:
            return
        self._handle(Path(event.src_path))

    def on_moved(self, event):
        # Browsers typically download to a temp file and rename it into place
        # once complete, which fires a "moved" event rather than "created".
        if event.is_directory:
            return
        self._handle(Path(event.dest_path))


def main() -> None:
    parser = argparse.ArgumentParser(description="Watch a folder for LinkedIn job XML files")
    parser.add_argument(
        "--folder",
        type=Path,
        default=Path.home() / "Downloads" / "LinkedInJobs",
        help="Folder the browser extension saves XML files into",
    )
    parser.add_argument(
        "--db",
        type=Path,
        default=Path(__file__).parent / "jobs.db",
        help="SQLite database file",
    )
    args = parser.parse_args()

    args.folder.mkdir(parents=True, exist_ok=True)
    processed_dir = args.folder / "processed"
    processed_dir.mkdir(exist_ok=True)

    conn = db.connect(args.db)

    backlog = sorted(args.folder.glob("*.xml"))
    if backlog:
        print(f"Processing {len(backlog)} existing file(s) in {args.folder}...")
        for path in backlog:
            process_file(path, conn, processed_dir)

    handler = XmlHandler(conn, processed_dir)
    observer = Observer()
    observer.schedule(handler, str(args.folder), recursive=False)
    observer.start()
    print(f"Watching {args.folder} for new job XML files... (Ctrl+C to stop)")

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        observer.stop()
    observer.join()
    conn.close()


if __name__ == "__main__":
    main()
