"""Decision ledger: a JSON file that remembers every proposal and what the reviewer decided.

Why a ledger: re-runs must be safe and must not re-propose anything already decided.
  * Each proposal has a deterministic key built from *what it would change*
    (e.g. dup:<loser_id>:<survivor_id>). Same facts -> same key.
  * approved / applied / rejected / failed keys are never put back in the queue.
  * If the facts change (new name on the website, different survivor...), the key
    changes, so the reviewer is asked again: that is a new decision, not a repeat.

JSON (not a database) keeps it readable and diff-able in git, which is also how the
scheduled GitHub Action carries state between runs. Writes are atomic (temp file +
rename) and guarded by a lock file that works on Windows, macOS and Linux.
"""
from __future__ import annotations

import json
import os
import threading
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator

OPEN = {"pending", "stale"}
DECIDED = {"approved", "applying", "applied", "rejected", "failed"}
STATUSES = ["pending", "applied", "rejected", "failed", "stale", "applying", "approved", "superseded"]


def now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


class StateStore:
    def __init__(self, path: Path):
        self.path = Path(path)
        self.lock_path = self.path.with_suffix(self.path.suffix + ".lock")
        self._thread_lock = threading.RLock()

    # ------------------------------------------------------------ locking + IO
    @contextmanager
    def _file_lock(self, timeout: float = 15.0) -> Iterator[None]:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        deadline = time.time() + timeout
        while True:
            try:
                fd = os.open(str(self.lock_path), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                os.write(fd, str(os.getpid()).encode())
                os.close(fd)
                break
            except FileExistsError:
                try:  # break a lock left behind by a crashed process
                    if time.time() - self.lock_path.stat().st_mtime > 120:
                        self.lock_path.unlink()
                        continue
                except FileNotFoundError:
                    continue
                if time.time() > deadline:
                    raise TimeoutError(f"Could not lock {self.lock_path}; delete it if no run is active.")
                time.sleep(0.1)
        try:
            yield
        finally:
            try:
                self.lock_path.unlink()
            except FileNotFoundError:
                pass

    def _read(self) -> dict:
        if not self.path.exists():
            return {"version": 1, "proposals": {}, "runs": [], "field_map": None}
        with self.path.open(encoding="utf-8") as fh:
            data = json.load(fh)
        data.setdefault("proposals", {})
        data.setdefault("runs", [])
        return data

    def _write(self, data: dict) -> None:
        tmp = self.path.with_suffix(".tmp")
        with tmp.open("w", encoding="utf-8") as fh:
            json.dump(data, fh, indent=2, ensure_ascii=False, sort_keys=False)
        os.replace(tmp, self.path)

    @contextmanager
    def transaction(self) -> Iterator[dict]:
        with self._thread_lock, self._file_lock():
            data = self._read()
            yield data
            self._write(data)

    def load(self) -> dict:
        with self._thread_lock:
            return self._read()

    # ------------------------------------------------------------ proposal lifecycle
    def upsert_run(self, proposals: list[dict], run_info: dict, field_map: dict | None) -> dict:
        """Merge a pipeline run into the ledger. Returns counts for the run summary."""
        counts = {"new": 0, "refreshed": 0, "skipped_decided": 0, "superseded": 0}
        ts = now_iso()
        seen = set()
        with self.transaction() as data:
            book = data["proposals"]
            for p in proposals:
                key = p["key"]
                seen.add(key)
                existing = book.get(key)
                if existing and existing["status"] in DECIDED:
                    existing["last_seen_at"] = ts
                    counts["skipped_decided"] += 1
                    continue
                record = {**p, "status": "pending", "updated_at": ts, "last_seen_at": ts,
                          "created_at": existing["created_at"] if existing else ts,
                          "decision": None, "result": existing.get("result") if existing else None,
                          "history": existing.get("history", []) if existing else []}
                book[key] = record
                counts["refreshed" if existing else "new"] += 1
            for key, rec in book.items():
                if rec["status"] in OPEN and key not in seen:
                    rec["status"] = "superseded"
                    rec["updated_at"] = ts
                    counts["superseded"] += 1
            if field_map:
                data["field_map"] = field_map
            data["runs"] = (data.get("runs") or [])[-49:] + [{**run_info, "at": ts, **counts}]
        return counts

    def get(self, key: str) -> dict | None:
        return self.load()["proposals"].get(key)

    def update(self, key: str, **changes) -> dict:
        with self.transaction() as data:
            rec = data["proposals"][key]
            rec.update(changes)
            rec["updated_at"] = now_iso()
            return dict(rec)

    def claim_for_apply(self, key: str, reviewer: str, note: str) -> dict:
        """Atomically move pending/failed -> applying (prevents double-apply on double-click)."""
        with self.transaction() as data:
            rec = data["proposals"].get(key)
            if not rec:
                raise KeyError(key)
            if rec["status"] not in ("pending", "failed"):
                raise ValueError(f"Proposal is '{rec['status']}', not pending.")
            rec["status"] = "applying"
            rec["decision"] = {"action": "approve", "by": reviewer, "at": now_iso(), "note": note}
            rec.setdefault("history", []).append(rec["decision"])
            rec["updated_at"] = now_iso()
            return json.loads(json.dumps(rec))

    def reject(self, key: str, reviewer: str, note: str) -> dict:
        with self.transaction() as data:
            rec = data["proposals"][key]
            if rec["status"] not in ("pending", "stale", "failed"):
                raise ValueError(f"Proposal is '{rec['status']}', cannot reject.")
            rec["status"] = "rejected"
            rec["decision"] = {"action": "reject", "by": reviewer, "at": now_iso(), "note": note}
            rec.setdefault("history", []).append(rec["decision"])
            rec["updated_at"] = now_iso()
            return dict(rec)

    def reopen(self, key: str, reviewer: str, note: str) -> dict:
        """A reviewer explicitly changes their mind about a rejection. Never done automatically."""
        with self.transaction() as data:
            rec = data["proposals"][key]
            if rec["status"] != "rejected":
                raise ValueError(f"Only rejected proposals can be reopened (this one is '{rec['status']}').")
            rec.setdefault("history", []).append({"action": "reopen", "by": reviewer, "at": now_iso(), "note": note})
            rec["status"] = "pending"
            rec["decision"] = None
            rec["updated_at"] = now_iso()
            return dict(rec)

    def recover_interrupted(self) -> int:
        """An 'applying' record means the process died mid-apply: mark it failed so it can be retried."""
        n = 0
        with self.transaction() as data:
            for rec in data["proposals"].values():
                if rec["status"] == "applying":
                    rec["status"] = "failed"
                    rec["result"] = {**(rec.get("result") or {}), "error": "Interrupted during apply; retry is safe."}
                    n += 1
        return n
