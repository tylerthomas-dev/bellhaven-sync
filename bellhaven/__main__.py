"""Command line entry point.

  python -m bellhaven doctor   # check API access, detected field names, parent account
  python -m bellhaven run      # scrape + match + queue proposals (never writes to the CRM)
  python -m bellhaven review   # open the local review app to approve / reject
  python -m bellhaven report   # print the last run's per-community results
"""
from __future__ import annotations

import argparse
import json
import sys

from . import scraper
from .config import load_config
from .crm import CRMClient
from .matcher import find_parent_id
from .pipeline import run_pipeline
from .state import StateStore


def cmd_run(args) -> int:
    cfg = load_config()
    report = run_pipeline(cfg, StateStore(cfg.state_path))
    pending = sum(1 for r in StateStore(cfg.state_path).load()["proposals"].values() if r["status"] == "pending")
    print(f"{pending} proposal(s) waiting for review. Start the review app with: python -m bellhaven review")
    return 0 if report else 1


def cmd_review(args) -> int:
    from .review_app import ReviewApp
    cfg = load_config()
    ReviewApp(cfg, StateStore(cfg.state_path)).serve()
    return 0


def cmd_doctor(args) -> int:
    cfg = load_config()
    crm = CRMClient(cfg.api_url, cfg.token)
    print(f"API: {cfg.api_url}")
    try:
        print("  /me ->", json.dumps(crm.me())[:300])
    except Exception as exc:
        print("  /me failed:", exc)
        return 1
    raw = crm.list_accounts_raw()
    accounts = crm.list_accounts()
    print(f"  accounts: {len(accounts)} (page_size used: {crm.page_size})")
    if raw:
        print("  sample record (raw JSON):")
        print("   ", json.dumps(raw[0], indent=2).replace("\n", "\n    "))
    print("  detected field names:", json.dumps(crm.fieldmap.keys))
    if crm.fieldmap.nested_address:
        print("  address is nested under:", crm.fieldmap.nested_address)
    try:
        pid = find_parent_id(accounts, cfg.parent_name, cfg.parent_id_override)
        print(f"  parent account: {pid}")
    except ValueError as exc:
        print("  parent account NOT found:", exc)
        return 1
    missing = [c for c in ("street", "city", "state", "zip", "parent_id", "lifetime_revenue", "outstanding_ar")
               if crm.fieldmap.keys[c] not in crm.fieldmap.observed and not crm.fieldmap.nested_address]
    if missing:
        print("  WARNING: these fields were not seen in the data (check names in crm.py FIELD_ALIASES):", missing)
    print(f"Website: {cfg.site_url}")
    result = scraper.scrape(cfg.site_url)
    print(f"  communities found: {len(result.locations)}; claims: {[c['text'] for c in result.count_claims]}")
    if result.warnings:
        print("  warnings:", result.warnings[:10])
    print("OK" if not missing else "Check warnings above")
    return 0


def cmd_report(args) -> int:
    cfg = load_config(require_token=False)
    try:
        rep = json.loads(cfg.last_run_path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        print("No run yet: python -m bellhaven run")
        return 1
    print(f"Run {rep['run_at']}: {rep['site']['found']} communities, {rep['crm']['accounts']} CRM accounts")
    for row in rep["locations"]:
        print(f"  {row['name'][:45]:45} {row['city'][:16]:16} {row['state']:3} {row['classification']}")
    for row in rep["orphans"]:
        print(f"  [not on site] {row['name'][:31]:31} {row['city'][:16]:16} {row['state']:3} {row['classification']}")
    return 0


def cmd_scrape(args) -> int:
    cfg = load_config(require_token=False)
    result = scraper.scrape(cfg.site_url)
    print(json.dumps({"coverage": result.coverage(), "locations": [l.to_dict() for l in result.locations]}, indent=2))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m bellhaven", description="Bellhaven website -> CRM ownership sync")
    sub = parser.add_subparsers(dest="command", required=True)
    for name, fn, help_text in [
        ("run", cmd_run, "scrape, match and queue proposals (no CRM writes)"),
        ("review", cmd_review, "start the local review app"),
        ("doctor", cmd_doctor, "check connectivity and detected API field names"),
        ("report", cmd_report, "print the last run's results"),
        ("scrape", cmd_scrape, "print scraped communities as JSON"),
    ]:
        sub.add_parser(name, help=help_text).set_defaults(func=fn)
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
