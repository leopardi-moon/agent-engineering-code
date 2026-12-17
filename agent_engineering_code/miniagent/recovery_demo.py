"""Chapter 7: reconcile a local publication after a lost acknowledgement."""

from __future__ import annotations

import hashlib
import json
import tempfile
from pathlib import Path

from .core import jsonl_logger

REPORT = "Example report: median latency is 90 ms.\n"
KEY = "lesson-7-report-1"


class LocalPublisher:
    """A one-writer fixture service that stores one complete report per key."""

    def __init__(self, directory: Path):
        self.directory = directory
        directory.mkdir(exist_ok=True)

    def path(self, key: str) -> Path:
        # Use an opaque filename so the caller's key is never a path.
        name = hashlib.sha256(key.encode()).hexdigest()
        return self.directory / f"{name}.txt"

    def lookup(self, key: str) -> str | None:
        try:
            return self.path(key).read_text(encoding="utf-8")
        except FileNotFoundError:
            return None

    def publish(self, key: str, report: str) -> None:
        existing = self.lookup(key)
        if existing is None:
            with tempfile.TemporaryDirectory(dir=self.directory) as staging:
                path = Path(staging) / "report.txt"
                path.write_text(report, encoding="utf-8")
                path.replace(self.path(key))
        elif existing != report:
            raise ValueError("This key already identifies different content")


def send_with_lost_ack(log_path: Path, publisher: LocalPublisher,
                       key: str, report: str) -> None:
    log = jsonl_logger(str(log_path))
    log({"status": "pending", "key": key, "report": report})
    publisher.publish(key, report)
    # Simulated timeout after the service stored the report.
    log({"status": "unknown", "key": key})


def reconcile(log_path: Path, publisher: LocalPublisher) -> str:
    events = [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines()]
    pending = next(event for event in events if event["status"] == "pending")
    key, report = pending["key"], pending["report"]
    if events[-1]["status"] == "confirmed":
        return "already confirmed"
    existing = publisher.lookup(key)
    if existing is None:
        publisher.publish(key, report)
        resolution = "sent once after the service confirmed absence"
    elif existing == report:
        resolution = "confirmed the existing report without sending again"
    else:
        raise ValueError("The stored report conflicts with the pending intent")
    jsonl_logger(str(log_path))({"status": "confirmed", "key": key})
    return resolution


def main() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        log_path = root / "events.jsonl"
        service = LocalPublisher(root / "published")
        send_with_lost_ack(log_path, service, KEY, REPORT)
        print("Initial send timed out after the service stored the report.")
        # A new controller can resume from the recorded intent.
        print("Recovery:", reconcile(log_path, LocalPublisher(root / "published")))
        print(log_path.read_text(encoding="utf-8"), end="")
        print("Reports stored:", len(list(service.directory.glob("*.txt"))))


if __name__ == "__main__":
    main()
