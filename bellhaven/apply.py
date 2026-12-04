"""Execute an APPROVED proposal against the CRM. This is the only module that writes.

Safety steps, in order:
  1. claim_for_apply: pending/failed -> applying, atomically (no double-apply).
  2. Re-read the affected accounts and check the proposal's preconditions. If the CRM
     changed since the run (someone already fixed it, AR changed...), nothing is
     written and the proposal is marked 'stale'; the next run re-plans it.
  3. Run the operations in order, saving progress after each one. A retry after a
     crash resumes where it stopped and never creates the same account twice
     (an existing identical account under the target parent is reused).
  4. Read the accounts back and store the final values as proof.
"""
from __future__ import annotations

from typing import Any

from .crm import Account, CRMClient, CRMError
from .normalize import compare_streets, names_equivalent, norm_city, norm_state
from .sop import billing_decision
from .state import StateStore, now_iso


def append_note(existing: str, addition: str) -> str:
    existing = (existing or "").strip()
    if addition in existing:
        return existing
    return f"{existing}\n{addition}".strip()


def _resolve(value: Any, created: dict[str, str]) -> Any:
    if isinstance(value, str) and value.startswith("$"):
        ref = value[1:]
        if ref not in created:
            raise CRMError(f"Reference {value} is not available yet.")
        return created[ref]
    return value


def check_preconditions(crm: CRMClient, preconditions: list[dict]) -> list[str]:
    problems: list[str] = []
    cache: dict[str, Account] = {}
    for pre in preconditions:
        aid = pre["account_id"]
        if aid not in cache:
            cache[aid] = crm.get_account(aid)
        acct = cache[aid]
        if not acct.id:
            problems.append(f"Account {aid} no longer exists.")
            continue
        if "field" in pre:
            actual = getattr(acct, pre["field"]) or ""
            if str(actual) != str(pre["equals"] or ""):
                problems.append(f"{acct.name}: {pre['field']} is now '{actual}' (expected '{pre['equals'] or ''}').")
        elif pre.get("check") == "billing_locked":
            locked = billing_decision(acct).locked
            if locked != pre["equals"]:
                problems.append(f"{acct.name}: billing lock is now {locked} (revenue/AR changed); SOP must be re-evaluated.")
    return problems


def find_existing(crm: CRMClient, fields: dict) -> Account | None:
    """Idempotency guard for creates: same name + same place + same parent already in the CRM?"""
    try:
        candidates = crm.list_accounts(q=fields.get("name", "")) or crm.list_accounts(
            city=fields.get("city", ""), state=fields.get("state", ""))
    except CRMError:
        return None
    for acct in candidates:
        if acct.retired or acct.parent_id != fields.get("parent_id"):
            continue
        if not names_equivalent(acct.name, fields.get("name")):
            continue
        if norm_state(acct.state) != norm_state(fields.get("state")) or norm_city(acct.city) != norm_city(fields.get("city")):
            continue
        if compare_streets(acct.street, fields.get("street")) in ("exact", "fuzzy", "unknown"):
            return acct
    return None


def verify(ops: list[dict], created: dict[str, str], after: dict[str, dict]) -> list[str]:
    """Read-back check: every field we wrote must now hold the value we sent."""
    problems = []
    for op in ops:
        if op["op"] == "create":
            aid = created.get(op["ref"], "")
            expected = {k: op["fields"][k] for k in ("name", "parent_id") if op["fields"].get(k)}
        else:
            aid = _resolve(op["account_id"], created)
            expected = {k: _resolve(v, created) for k, v in op["fields"].items() if k not in ("note_append", "note")}
        snap = after.get(aid, {})
        for field_name, value in expected.items():
            if str(snap.get(field_name) or "") != str(value or ""):
                problems.append(f"{aid} {field_name} = '{snap.get(field_name)}' (sent '{value}')")
    return problems


def apply_proposal(store: StateStore, crm: CRMClient, key: str, reviewer: str, note: str = "") -> dict:
    rec = store.claim_for_apply(key, reviewer, note)
    result = dict(rec.get("result") or {})
    created: dict[str, str] = dict(result.get("created_ids") or {})
    done: set[int] = set(result.get("done_ops") or [])
    log: list[str] = list(result.get("log") or [])
    touched: list[str] = []

    def save_progress(**extra) -> None:
        store.update(key, result={**result, "created_ids": created, "done_ops": sorted(done), "log": log, **extra})

    try:
        if not done:
            problems = check_preconditions(crm, rec.get("preconditions") or [])
            if problems:
                store.update(key, status="stale", result={"error": " ".join(problems), "checked_at": now_iso()})
                return store.get(key) or {}

        for i, op in enumerate(rec["ops"]):
            if op["op"] == "create":
                fields = {k: v for k, v in op["fields"].items() if v not in (None, "")}
                if i not in done:
                    existing = find_existing(crm, fields)
                    acct = existing or crm.create_account(fields)
                    if not acct.id:  # API didn't echo the record; look it up
                        acct = find_existing(crm, fields) or acct
                    if not acct.id:
                        raise CRMError("Create succeeded but no account id was returned or found.")
                    created[op["ref"]] = acct.id
                    log.append(f"{'reused existing' if existing else 'created'} account {acct.id} ({acct.name})")
                touched.append(created[op["ref"]])
            elif op["op"] == "update":
                target = _resolve(op["account_id"], created)
                if i not in done:
                    fields = {k: _resolve(v, created) for k, v in op["fields"].items()}
                    if "note_append" in fields:
                        current = crm.get_account(target)
                        fields["note"] = append_note(current.note, fields.pop("note_append"))
                    crm.update_account(target, fields)
                    log.append(f"updated {target}: {', '.join(sorted(fields))}")
                touched.append(target)
            else:
                raise CRMError(f"Unknown operation {op['op']}")
            done.add(i)
            save_progress()

        after = {aid: crm.get_account(aid).snapshot() for aid in dict.fromkeys(touched)}
        mismatches = verify(rec["ops"], created, after)
        if mismatches:
            raise CRMError("The API accepted the write, but reading it back shows: " + "; ".join(mismatches)
                           + ". Check field names with `python -m bellhaven doctor`.")
        store.update(key, status="applied", result={**result, "created_ids": created, "done_ops": sorted(done),
                                                    "log": log, "applied_at": now_iso(), "after": after})
    except Exception as exc:  # keep the error visible in the review app; retry is safe
        store.update(key, status="failed", result={**result, "created_ids": created, "done_ops": sorted(done),
                                                   "log": log, "error": str(exc), "failed_at": now_iso()})
    return store.get(key) or {}
