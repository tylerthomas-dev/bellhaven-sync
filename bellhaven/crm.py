"""CRM API client.

The sandbox's OpenAPI spec doesn't publish field schemas, so the client learns the
real field names from the records the API returns (FieldMap.detect) and writes
back using those same names. `python -m bellhaven doctor` prints what it detected.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any

from . import http
from .normalize import parse_money

# canonical name -> candidate API field names (first match wins)
FIELD_ALIASES: dict[str, list[str]] = {
    "id": ["id", "account_id", "Id", "ID"],
    "name": ["name", "account_name", "Name"],
    "parent_id": ["parent_id", "parentId", "ParentId", "parent_account_id", "parent_account", "parent"],
    "street": ["billing_street", "street", "street_address", "address_line1", "address_line_1", "address1",
               "address", "BillingStreet"],
    "city": ["billing_city", "city", "BillingCity"],
    "state": ["billing_state", "state", "state_code", "BillingState"],
    "zip": ["billing_zip", "billing_postal_code", "zip", "zip_code", "postal_code", "zipcode", "BillingPostalCode"],
    "phone": ["phone", "phone_number", "Phone"],
    "care_type": ["care_type", "care_types", "type", "facility_type", "account_type", "careType"],
    "status": ["status", "Status"],
    "note": ["note", "notes", "Note"],
    "duplicate_of": ["duplicate_of_account", "duplicate_of_account_id", "duplicate_of", "duplicateOfAccount"],
    "chow_current": ["chow_current_account", "chow_current_account_id", "chowCurrentAccount"],
    "lifetime_revenue": ["lifetime_revenue", "lifetimeRevenue"],
    "outstanding_ar": ["outstanding_ar", "outstandingAr", "outstanding_AR"],
}
# Used when a field never appears in the data (names from the exercise brief).
DEFAULT_KEYS = {
    "id": "id", "name": "name", "parent_id": "parent_id", "street": "street", "city": "city",
    "state": "state", "zip": "zip", "phone": "phone", "care_type": "care_type", "status": "status",
    "note": "note", "duplicate_of": "duplicate_of_account", "chow_current": "chow_current_account",
    "lifetime_revenue": "lifetime_revenue", "outstanding_ar": "outstanding_ar",
}
ADDRESS_FIELDS = ("street", "city", "state", "zip")
NESTED_ADDRESS_KEYS = ("billing_address", "address")
LIST_KEYS = ("items", "data", "results", "accounts", "contacts", "records", "rows")


class CRMError(Exception):
    pass


@dataclass
class FieldMap:
    keys: dict[str, str] = field(default_factory=lambda: dict(DEFAULT_KEYS))
    nested_address: str = ""          # e.g. "billing_address" if the API nests the address
    observed: list[str] = field(default_factory=list)

    @classmethod
    def detect(cls, records: list[dict]) -> "FieldMap":
        seen: set[str] = set()
        nested = ""
        inner: set[str] = set()
        for rec in records[:50]:
            seen.update(rec.keys())
            for nk in NESTED_ADDRESS_KEYS:
                if isinstance(rec.get(nk), dict):
                    nested = nested or nk
                    inner.update(rec[nk].keys())
        keys: dict[str, str] = {}
        for canon, aliases in FIELD_ALIASES.items():
            pool = inner if (nested and canon in ADDRESS_FIELDS) else seen
            keys[canon] = next((a for a in aliases if a in pool and not (a == nested)), DEFAULT_KEYS[canon])
        return cls(keys=keys, nested_address=nested, observed=sorted(seen))

    def get(self, raw: dict, canon: str) -> Any:
        if self.nested_address and canon in ADDRESS_FIELDS:
            box = raw.get(self.nested_address) or {}
            return box.get(self.keys[canon]) if isinstance(box, dict) else None
        if canon in self.keys and self.keys[canon] in raw:
            return raw.get(self.keys[canon])
        for alias in FIELD_ALIASES.get(canon, []):  # tolerate mixed shapes
            if alias in raw and not (alias in NESTED_ADDRESS_KEYS and isinstance(raw[alias], dict)):
                return raw[alias]
        return None

    def to_api(self, fields: dict[str, Any]) -> dict[str, Any]:
        body: dict[str, Any] = {}
        for canon, value in fields.items():
            if self.nested_address and canon in ADDRESS_FIELDS:
                body.setdefault(self.nested_address, {})[self.keys[canon]] = value
            else:
                body[self.keys.get(canon, canon)] = value
        return body

    def to_dict(self) -> dict:
        return {"keys": self.keys, "nested_address": self.nested_address, "observed": self.observed}

    @classmethod
    def from_dict(cls, d: dict | None) -> "FieldMap":
        if not d:
            return cls()
        return cls(keys={**DEFAULT_KEYS, **d.get("keys", {})}, nested_address=d.get("nested_address", ""),
                   observed=d.get("observed", []))


def _s(v: Any) -> str:
    if isinstance(v, dict):  # reference returned as an object, e.g. {"id": "...", "name": "..."}
        v = v.get("id")
    if isinstance(v, list):  # e.g. care types as a list
        v = ", ".join(str(x) for x in v)
    return "" if v is None else str(v).strip()


@dataclass
class Account:
    id: str
    name: str
    parent_id: str
    street: str
    city: str
    state: str
    zip: str
    phone: str
    care_type: str
    status: str
    note: str
    duplicate_of: str
    chow_current: str
    lifetime_revenue: float
    outstanding_ar: float
    raw: dict = field(default_factory=dict, repr=False)

    @classmethod
    def from_raw(cls, raw: dict, fm: FieldMap) -> "Account":
        g = lambda c: fm.get(raw, c)  # noqa: E731
        return cls(
            id=_s(g("id")), name=_s(g("name")), parent_id=_s(g("parent_id")),
            street=_s(g("street")), city=_s(g("city")), state=_s(g("state")), zip=_s(g("zip")),
            phone=_s(g("phone")), care_type=_s(g("care_type")), status=_s(g("status")) or "Active",
            note=_s(g("note")), duplicate_of=_s(g("duplicate_of")), chow_current=_s(g("chow_current")),
            lifetime_revenue=parse_money(g("lifetime_revenue")), outstanding_ar=parse_money(g("outstanding_ar")),
            raw=raw,
        )

    @property
    def retired(self) -> bool:
        """Already resolved as a duplicate or a CHOW predecessor: never a match candidate."""
        return bool(self.duplicate_of or self.chow_current)

    def snapshot(self) -> dict:
        return {k: getattr(self, k) for k in (
            "id", "name", "parent_id", "street", "city", "state", "zip", "phone", "care_type", "status",
            "note", "duplicate_of", "chow_current", "lifetime_revenue", "outstanding_ar")}


def extract_items(payload: Any) -> list[dict]:
    if isinstance(payload, list):
        return [p for p in payload if isinstance(p, dict)]
    if isinstance(payload, dict):
        for key in LIST_KEYS:
            if isinstance(payload.get(key), list):
                return [p for p in payload[key] if isinstance(p, dict)]
        lists = [v for v in payload.values() if isinstance(v, list)]
        if len(lists) == 1:
            return [p for p in lists[0] if isinstance(p, dict)]
    return []


def extract_record(payload: Any) -> dict:
    if isinstance(payload, dict):
        for key in ("account", "data", "item", "record", "contact"):
            if isinstance(payload.get(key), dict):
                return payload[key]
        return payload
    return {}


def extract_total(payload: Any) -> int | None:
    if isinstance(payload, dict):
        for key in ("total", "count", "total_count", "totalCount"):
            if isinstance(payload.get(key), int):
                return payload[key]
    return None


class CRMClient:
    def __init__(self, api_url: str, token: str, timeout: float = 20.0):
        self.api_url = api_url.rstrip("/")
        self.token = token
        self.timeout = timeout
        self.fieldmap = FieldMap()
        self.page_size = 100
        self.calls = 0

    # -- plumbing
    def _call(self, method: str, path: str, params: dict | None = None, body: Any = None) -> Any:
        self.calls += 1
        try:
            _status, text = http.request(
                method, self.api_url + path, params=params, json_body=body, timeout=self.timeout,
                headers={"Authorization": f"Bearer {self.token}"},
            )
        except http.HTTPError as exc:
            raise CRMError(f"{method} {path} failed: HTTP {exc.status}: {exc.body[:500]}") from exc
        except Exception as exc:  # network
            raise CRMError(f"{method} {path} failed: {exc}") from exc
        if not text.strip():
            return {}
        try:
            return json.loads(text)
        except ValueError as exc:
            raise CRMError(f"{method} {path} returned non-JSON: {text[:200]}") from exc

    # -- reads
    def me(self) -> Any:
        return self._call("GET", "/me")

    def list_accounts_raw(self, **filters: Any) -> list[dict]:
        out: list[dict] = []
        seen: set[str] = set()
        page = 1
        while page < 1000:
            params = {**filters, "page": page, "page_size": self.page_size}
            try:
                payload = self._call("GET", "/accounts", params=params)
            except CRMError as exc:
                if "422" in str(exc) and self.page_size > 50:
                    self.page_size = 50  # the API may cap page_size; retry smaller
                    continue
                raise
            items = extract_items(payload)
            fresh = [i for i in items if json.dumps(i, sort_keys=True) not in seen]
            for i in fresh:
                seen.add(json.dumps(i, sort_keys=True))
            out.extend(fresh)
            total = extract_total(payload)
            if not fresh or len(items) < self.page_size or (total is not None and len(out) >= total):
                break
            page += 1
        return out

    def list_accounts(self, **filters: Any) -> list[Account]:
        raw = self.list_accounts_raw(**filters)
        if raw and not filters:
            self.fieldmap = FieldMap.detect(raw)
        return [Account.from_raw(r, self.fieldmap) for r in raw]

    def get_account(self, account_id: str) -> Account:
        return Account.from_raw(extract_record(self._call("GET", f"/accounts/{account_id}")), self.fieldmap)

    def count_contacts(self, account_id: str) -> int | None:
        try:
            payload = self._call("GET", "/contacts", params={"account_id": account_id})
        except CRMError:
            return None
        total = extract_total(payload)
        return total if total is not None else len(extract_items(payload))

    # -- writes (only ever called from apply.py, after a human approved the proposal)
    def create_account(self, fields: dict[str, Any]) -> Account:
        payload = self._call("POST", "/accounts", body=self.fieldmap.to_api(fields))
        return Account.from_raw(extract_record(payload), self.fieldmap)

    def update_account(self, account_id: str, fields: dict[str, Any]) -> Account:
        payload = self._call("PATCH", f"/accounts/{account_id}", body=self.fieldmap.to_api(fields))
        return Account.from_raw(extract_record(payload), self.fieldmap)
