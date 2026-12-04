"""One pipeline run: scrape -> load CRM -> match -> record proposals. Never writes to the CRM."""
from __future__ import annotations

import json
from typing import Callable

from . import scraper
from .config import Config
from .crm import CRMClient
from .matcher import Reconciler, find_parent_id
from .state import StateStore, now_iso


def run_pipeline(cfg: Config, store: StateStore, crm: CRMClient | None = None,
                 fetch: Callable[[str], str] | None = None, log: Callable[[str], None] = print) -> dict:
    crm = crm or CRMClient(cfg.api_url, cfg.token)

    log(f"Scraping {cfg.site_url} ...")
    scraped = scraper.scrape(cfg.site_url, fetch=fetch)
    locations = scraped.locations
    log(f"  {len(locations)} communities found across {scraped.pages_crawled} pages")
    for claim in scraped.count_claims:
        log(f"  site claims {claim['count']} communities on {claim['page']}")
    if scraped.outside_directory:
        log(f"  linked only outside the directory: {', '.join(scraped.outside_directory)}")
    if not locations:
        raise RuntimeError("Scraper found no communities; refusing to continue (would flag every account as orphaned).")

    log("Loading CRM accounts ...")
    accounts = crm.list_accounts()
    parent_id = find_parent_id(accounts, cfg.parent_name, cfg.parent_id_override)
    log(f"  {len(accounts)} accounts; parent account {parent_id}")

    rec = Reconciler(locations, accounts, parent_id, contact_counter=crm.count_contacts, site_url=cfg.site_url)
    rec.outside_directory = set(scraped.outside_directory)
    out = rec.run()

    counts = store.upsert_run(out.proposals, {"locations": len(locations), "accounts": len(accounts),
                                              "proposals": len(out.proposals)}, crm.fieldmap.to_dict())
    report = {
        "run_at": now_iso(),
        "site": scraped.coverage(),
        "crm": {"accounts": len(accounts), "parent_id": parent_id, "field_map": crm.fieldmap.to_dict(),
                "api_calls": crm.calls},
        "stats": out.stats,
        "locations": out.locations,
        "orphans": out.orphans,
        "ledger": counts,
    }
    cfg.data_dir.mkdir(parents=True, exist_ok=True)
    cfg.last_run_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    log(f"Proposals this run: {len(out.proposals)} | new {counts['new']}, refreshed {counts['refreshed']}, "
        f"already decided {counts['skipped_decided']}, superseded {counts['superseded']}")
    return report
