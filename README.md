# Bellhaven → CRM ownership sync

Keeps the CRM's facility → parent links correct for one operator (Bellhaven Senior Living).
It scrapes every community from the operator's website, matches each one to a CRM account,
and turns every discrepancy into a **proposal** with evidence. A reviewer approves or rejects
each proposal in a small local web app; **only approved proposals are written to the CRM**.

Python 3.9+ standard library only. No `pip install`, no API keys besides the CRM token.

```
website ──scrape──▶ 35 communities ─┐
                                    ├─▶ match ─▶ proposals (+evidence) ─▶ review app ─▶ approve ─▶ CRM API
CRM API ──read───▶ 121 accounts ────┘                     │                          └▶ reject ─▶ ledger
                                                          └──────── data/state.json (decision ledger) ◀┘
```

## Quick start

```bash
# 1. token (never committed)
cp .env.example .env          # Windows: copy .env.example .env
#    then edit .env and paste your CRM token

# 2. sanity check: API access, detected field names, parent account, scraper
python -m bellhaven doctor

# 3. scrape + match + queue proposals (read-only, never writes to the CRM)
python -m bellhaven run

# 4. review: open http://127.0.0.1:8765, approve / reject each card
python -m bellhaven review

# optional
python -m bellhaven report     # per-community result of the last run
python -m unittest discover -s tests -t .   # 27 tests against a local mock of the site + API
python -m tests.demo_server    # full flow on a local replica (no token): rehearse or demo changes
```

On Windows use `py` instead of `python` if `python` isn't on your PATH.

## What a run finds (sandbox, Dec 2026)

| Result | Count | Examples |
|---|---|---|
| Confident match, no change | 18 | 4 of them only differ cosmetically ("Rehab and" vs "Rehabilitation &") |
| Rename (outdated name) | 3 | Sunny Acres Retirement Home → Bellhaven Willow Creek |
| Re-parent | 2 | Bellhaven Crossings of Lima still under Harborview |
| Rename + re-parent | 2 | Cedar Trail of Zanesville → Bellhaven of Zanesville |
| Change of ownership (billing SOP) | 2 | Bellhaven of Tiffin: $84k revenue, $12.4k open AR |
| Duplicates retired | 7 | 3 records at 3313 Wilmington Pike, Kettering |
| Missing → create | 4 | Bellhaven of Batavia, Amberly Manor (Hudson, OH) |
| Not on website | 3 | Bellhaven of Sandusky (sold to Millstone), Alliance, Coldwater |

## Matching rules

1. **Crawl, don't paginate.** The directory says "34 communities" and the homepage says
   "35". The 35th (Bellhaven Meadows of Findlay, newly acquired) is linked only from the homepage.
   The scraper follows every same-site link and collects every `/communities/<slug>`.
2. **State gate.** A different state is never the same facility. "Amberly Manor" exists in the
   CRM, but in Colorado Springs; the website's Amberly Manor is in Hudson, OH.
3. **Street address is identity.** Names change with every acquisition; buildings don't move.
   Streets are normalized (`Pk`/`Pike`, `NW`/`Northwest`, `Rd`/`Road`, `St`/`Saint`...), so
   `3313 Wilmington Pk` = `3313 Wilmington Pike`. Same street + same city or ZIP = same facility.
4. **A different street number vetoes a match** even when the names look alike:
   "Union Square Senior Living" (240 Market St, Juniper Point) is *not* "Bellhaven at Union
   Square" (118 Union Square Dr). Likewise "Bellhaven of New Carlisle" (OH) ≠ "Bellhaven of Carlisle" (PA).
5. Only if the CRM record has **no street** do we fall back to same city + similar name.
6. **Names decide renames, not matches.** Cosmetic differences (`&`/`and`, `Centre`/`Center`,
   `of`/`at`, punctuation) count as equal; anything else is an outdated name → rename.

## How each case is handled

| Case | Action written on approval |
|---|---|
| Confident match | nothing |
| Outdated name | `PATCH name` (+ audit note) |
| Wrong / missing parent, **no open AR** | `PATCH parent_id` directly |
| Wrong parent, **revenue history AND AR > 0** | old account untouched; `POST` new account under Bellhaven; `PATCH chow_current_account` on the old one |
| Several CRM records at one address | keep one survivor (fixed if needed); others get `duplicate_of_account` = survivor + `status=Inactive` |
| Community not in CRM | `POST` new account under Bellhaven with the website's address and care type |
| Under Bellhaven but not on the website, and **another operator's record is at the same address** | facility was sold: CHOW link to that record if billing-locked, otherwise mark duplicate of it |
| Under Bellhaven but not on the website, no other evidence | `status=Needs Review` + note; parent left alone (closed vs. sold needs a human) |

**Survivor choice** (one function, `survivor_key` in `matcher.py`), in order: already under the
correct parent → Active → no open-AR billing lock → agrees most with the website (name, street,
phone) → most contacts → most revenue history → most complete → lowest id (deterministic tie-break).

## Safety

* **Approval gate.** `run` only reads. `apply.py` is the only code that writes, and it runs only from an Approve click.
* **Preconditions.** Before writing, the affected accounts are re-read. If anything changed
  since the run (someone fixed it, AR moved), nothing is written and the card is marked *stale*.
* **Read-back verification.** After writing, the accounts are read again; if the API accepted a
  field but didn't store it, the card is marked *failed* with the details.
* **Crash-safe.** Progress is saved after each API call. A retry resumes, and a create never
  happens twice (an identical account under the target parent is reused).
* **No double-apply.** Approve atomically moves a card to *applying*; a second click is refused.

## Daily run & re-run safety

* `.github/workflows/daily-sync.yml`: daily at 10:17 UTC, plus a manual button. Runs the tests,
  then `python -m bellhaven run` with the `CRM_TOKEN` secret, then commits the ledger back.
* `deploy/crontab.txt`: same thing on a local machine (cron or Windows Task Scheduler).
* Every proposal has a deterministic key built from what it would change
  (`dup:<loser>:<survivor>`, `fix:<id>:<hash of changes>`, `create:<slug>`...).
  Approved / applied / rejected keys are never queued again. If the facts change (e.g. a new
  name appears on the website), the key changes and the reviewer is asked again, since that's a new decision.
* After changes are applied, the CRM agrees with the website, so a re-run proposes nothing
  (covered by `test_approve_everything_then_rerun_is_clean`).
* A rejected card can be **reopened** by a reviewer (audit history kept); it is never reopened automatically.

## Field names

The sandbox's OpenAPI spec has no field schemas, so `crm.py` detects the real names from the
records the API returns (e.g. `billing_street` vs `street`) and writes back with the same names.
`python -m bellhaven doctor` prints a raw record and the detected mapping. The tests run the whole
flow against two different API "dialects" to prove nothing depends on a guessed name.

## Layout

```
bellhaven/
  scraper.py     crawl site, parse community pages by visible labels (JSON-LD/microdata if present)
  normalize.py   name / street / city / ZIP / care-type normalization
  crm.py         API client + field-name detection
  matcher.py     matching, survivor choice, proposal building (no writes)
  sop.py         billing SOP rule (12 lines)
  state.py       decision ledger (JSON, atomic writes, cross-platform lock)
  apply.py       the only writer: preconditions, ops, read-back verification
  pipeline.py    one run = scrape + read CRM + match + record proposals
  review_app.py  local web UI (stdlib http.server)
tests/           local mock of website + CRM API (two dialects), 27 tests, demo_server.py (offline replica)
.github/workflows/daily-sync.yml, deploy/crontab.txt
```

## Assumptions & limits

* The website is the source of truth for what Bellhaven operates today.
* A stale street in the CRM would block an address match (the record would surface as
  "missing" + "not on website"). The reviewer sees both cards and can reject; a future
  improvement is a "possible match, address differs" card.
* Phone numbers in the sandbox look randomized, so phone is only a tie-breaker, never a match signal.
* Single reviewer, local ledger. For a team: move the ledger to a database and put the app behind SSO.
