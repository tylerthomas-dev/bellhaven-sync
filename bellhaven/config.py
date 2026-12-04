"""Runtime configuration, read from environment variables (or a local .env file).

Nothing secret is hard-coded: the CRM token comes from CRM_TOKEN.
"""
from __future__ import annotations

import getpass
import os
from dataclasses import dataclass
from pathlib import Path

DEFAULT_BASE_URL = "https://analyst-assessment-production.up.railway.app"
PROJECT_ROOT = Path(__file__).resolve().parent.parent


def load_dotenv(path: Path) -> None:
    """Minimal .env loader (KEY=VALUE lines). Real env vars always win."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


@dataclass(frozen=True)
class Config:
    site_url: str            # operator website root
    api_url: str             # CRM API base, e.g. https://.../api/v1
    crm_browser_url: str     # read-only CRM browser root (for "view in CRM" links)
    token: str
    data_dir: Path
    parent_name: str         # name of the operator's parent account in the CRM
    parent_id_override: str  # optional: pin the parent account id instead of detecting it
    reviewer: str
    host: str
    port: int

    @property
    def state_path(self) -> Path:
        return self.data_dir / "state.json"

    @property
    def last_run_path(self) -> Path:
        return self.data_dir / "last_run.json"

    def account_link(self, account_id: str) -> str:
        return f"{self.crm_browser_url.rstrip('/')}/{self.token}/accounts/{account_id}"


def load_config(require_token: bool = True) -> Config:
    load_dotenv(PROJECT_ROOT / ".env")
    base = os.environ.get("BASE_URL", DEFAULT_BASE_URL).rstrip("/")
    token = os.environ.get("CRM_TOKEN", "").strip()
    if require_token and not token:
        raise SystemExit(
            "CRM_TOKEN is not set. Copy .env.example to .env and paste your token, "
            "or set the CRM_TOKEN environment variable."
        )
    try:
        reviewer_default = getpass.getuser()
    except Exception:  # pragma: no cover - getuser can fail in odd environments
        reviewer_default = "reviewer"
    return Config(
        site_url=os.environ.get("SITE_URL", base).rstrip("/"),
        api_url=os.environ.get("CRM_API_URL", base + "/api/v1").rstrip("/"),
        crm_browser_url=os.environ.get("CRM_BROWSER_URL", base + "/crm").rstrip("/"),
        token=token,
        data_dir=Path(os.environ.get("DATA_DIR", PROJECT_ROOT / "data")),
        parent_name=os.environ.get("PARENT_NAME", "Bellhaven Senior Living"),
        parent_id_override=os.environ.get("PARENT_ACCOUNT_ID", "").strip(),
        reviewer=os.environ.get("REVIEWER", reviewer_default),
        host=os.environ.get("REVIEW_HOST", "127.0.0.1"),
        port=int(os.environ.get("REVIEW_PORT", "8765")),
    )
