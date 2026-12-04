"""Offline demo: run the whole flow against the local mock sandbox (no token, no network).

    python -m tests.demo_server          # then open the printed review-app URL

Useful to rehearse the review flow, or to demo a code change end to end without touching
the real CRM sandbox (which, once corrected, has nothing left to propose).
"""
from __future__ import annotations

import tempfile
from pathlib import Path

from bellhaven.config import Config
from bellhaven.pipeline import run_pipeline
from bellhaven.review_app import ReviewApp
from bellhaven.state import StateStore
from tests import mock_server


def main(port: int = 8766) -> None:
    server, _world, base = mock_server.start("A")
    cfg = Config(site_url=base, api_url=base + "/api/v1", crm_browser_url=base + "/crm", token=mock_server.TOKEN,
                 data_dir=Path(tempfile.mkdtemp(prefix="bellhaven-demo-")), parent_name="Bellhaven Senior Living",
                 parent_id_override="", reviewer="demo", host="127.0.0.1", port=port)
    store = StateStore(cfg.state_path)
    app = ReviewApp(cfg, store)
    run_pipeline(cfg, store, app.crm)
    print(f"Mock website + CRM API: {base}   (ledger: {cfg.data_dir})")
    app.serve()
    server.shutdown()


if __name__ == "__main__":
    main()
