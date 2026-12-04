"""Local stand-in for the Bellhaven website + CRM sandbox API, used by the tests.

Two API "dialects" make sure the client doesn't depend on guessed field names:
  A: billing_street/billing_city/... , {"items": [...], "total": n}, page_size <= 100
  B: street/city/...,                  {"data": [...], "meta": {...}}, page_size <= 50,
     money as strings like "$47,000"
"""
from __future__ import annotations

import copy
import json
import random
import string
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from tests import world

TOKEN = "test-token"

DIALECTS = {
    "A": {"street": "billing_street", "city": "billing_city", "state": "billing_state", "zip": "billing_zip",
          "envelope": "items", "max_page_size": 100, "money_as_string": False},
    "B": {"street": "street", "city": "city", "state": "state", "zip": "zip",
          "envelope": "data", "max_page_size": 50, "money_as_string": True},
}
COMMON = {"id": "id", "name": "name", "parent_id": "parent_id", "phone": "phone", "care_type": "care_type",
          "status": "status", "note": "note", "duplicate_of": "duplicate_of_account",
          "chow_current": "chow_current_account", "lifetime_revenue": "lifetime_revenue",
          "outstanding_ar": "outstanding_ar"}
STATUSES = {"Active", "Inactive", "Needs Review"}


class World:
    def __init__(self, dialect: str = "A"):
        self.d = DIALECTS[dialect]
        self.keys = {**COMMON, **{k: self.d[k] for k in ("street", "city", "state", "zip")}}
        self.rev_keys = {v: k for k, v in self.keys.items()}
        self.accounts = {a["id"]: a for a in world.crm_accounts()}
        self.contacts = world.contact_counts()
        self.calls: list[tuple[str, str]] = []
        self.fail_patches = 0  # >0: next N PATCH calls return HTTP 500
        self.lock = threading.Lock()

    # dialect rendering
    def render(self, acct: dict) -> dict:
        out = {}
        for canon, key in self.keys.items():
            val = acct.get(canon)
            if canon in ("lifetime_revenue", "outstanding_ar") and self.d["money_as_string"]:
                val = f"${val:,.0f}"
            if canon in ("parent_id", "duplicate_of", "chow_current") and not val:
                val = None
            out[key] = val
        return out

    def parse_body(self, body: dict) -> tuple[dict, list[str]]:
        canon, unknown = {}, []
        for k, v in body.items():
            if k in self.rev_keys and k != "id":
                canon[self.rev_keys[k]] = v
            else:
                unknown.append(k)
        return canon, unknown

    def new_id(self) -> str:
        return "001" + "".join(random.choices(string.ascii_uppercase + string.digits, k=15))


class Handler(BaseHTTPRequestHandler):
    world: World = None  # set by start()

    def log_message(self, *a):
        pass

    def _send(self, status: int, body, ctype="application/json"):
        data = (json.dumps(body) if ctype == "application/json" else body).encode()
        self.send_response(status)
        self.send_header("Content-Type", ctype + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _html(self, body: str, status=200):
        self._send(status, body, "text/html")

    def _auth(self) -> bool:
        if self.headers.get("Authorization") != f"Bearer {TOKEN}":
            self._send(401, {"detail": "Invalid or missing token"})
            return False
        return True

    # -------------------------------------------------------------- website
    def site(self, url):
        path, q = url.path.rstrip("/") or "/", parse_qs(url.query)
        locs = world.SITE
        nav = ('<header><a href="/">Bellhaven <strong>Senior Living</strong></a><nav><a href="/">Home</a>'
               '<a href="/communities">Our Communities</a><a href="/about">About Us</a></nav></header>')
        foot = "<footer>&copy; 2026 Bellhaven Senior Living. All rights reserved. &middot; Corporate Office: 400 Bellhaven Way, Columbus, OH</footer>"
        if path == "/":
            return self._html(f"<html><head><title>Bellhaven Senior Living</title></head><body>{nav}<main>"
                              "<h1>Care that feels like family.</h1><p>Today we proudly serve 35 communities and growing.</p>"
                              '<p><a href="/communities">community directory</a></p>'
                              '<p><b>New this year:</b> we welcome <a href="/communities/bellhaven-meadows-of-findlay">'
                              f"Bellhaven Meadows of Findlay</a>.</p></main>{foot}</body></html>")
        if path == "/about":
            return self._html(f"<html><body>{nav}<h1>About Bellhaven</h1><p>Harborview 2025, Cedar Trail 2026.</p>{foot}</body></html>")
        if path == "/communities":
            page = int(q.get("page", ["1"])[0])
            listed = [l for l in locs if l[8] == page]
            cards = "".join(f'<li class="card"><h3><a href="/communities/{l[0]}">{l[1]}</a></h3>'
                            f"<p>{l[3]}, {l[4]}</p><p>{''.join(f'<span>{o}</span>' for o in l[7])}</p></li>" for l in listed)
            pager = (f'<a href="/communities?page={page - 1}">&larr; Previous</a>' if page > 1 else "") + \
                    f"<span>Page {page} / 3</span>" + (f'<a href="/communities?page={page + 1}">Next &rarr;</a>' if page < 3 else "")
            return self._html(f"<html><head><title>Our Communities</title></head><body>{nav}<main><h1>Our Communities</h1>"
                              f"<p>Page {page} of 3 &middot; 34 communities listed</p><ul>{cards}</ul><nav>{pager}</nav></main>{foot}</body></html>")
        if path.startswith("/communities/"):
            slug = path.split("/")[-1]
            loc = next((l for l in locs if l[0] == slug), None)
            if not loc:
                return self._html("<h1>Not found</h1>", 404)
            s, name, street, city, state, zp, phone, offers, _ = loc
            if len(slug) % 2:  # two markup variants to keep the parser honest
                facts = (f"<dl><dt>Address</dt><dd>{street}<br>{city}, {state} {zp}</dd><dt>Care Offerings</dt><dd>"
                         + "".join(f"<span class='tag'>{o}</span>" for o in offers) +
                         f"</dd><dt>Administrator</dt><dd>Pat Lee</dd><dt>Phone</dt><dd>{phone}</dd></dl>")
            else:
                facts = (f"<div class='f'><h3>Address</h3><p>{street}<br/>\n{city}, {state} {zp}</p></div>"
                         f"<div class='f'><h3>Care Offerings</h3><ul>{''.join(f'<li>{o}</li>' for o in offers)}</ul></div>"
                         f"<div class='f'><h3>Administrator</h3><p>Pat Lee</p></div><div class='f'><h3>Phone</h3><p>{phone}</p></div>")
            return self._html(f"<html><head><title>{name} &mdash; Bellhaven Senior Living</title></head><body>{nav}<main>"
                              f"<h1>{name}</h1>{facts}<p><a href='/communities'>&larr; Back to all communities</a></p></main>{foot}</body></html>")
        return self._html("<h1>Not found</h1>", 404)

    # -------------------------------------------------------------- API
    def do_GET(self):
        url = urlparse(self.path)
        w = self.world
        if not url.path.startswith("/api/"):
            if url.path.startswith("/crm/"):
                aid = url.path.rstrip("/").split("/")[-1]
                a = w.accounts.get(aid)
                return self._html(f"<h1>{a['name'] if a else 'Not found'}</h1>", 200 if a else 404)
            return self.site(url)
        if not self._auth():
            return
        w.calls.append(("GET", self.path))
        q = {k: v[0] for k, v in parse_qs(url.query).items()}
        if url.path == "/api/v1/me":
            return self._send(200, {"candidate": "Test Candidate", "token": TOKEN})
        if url.path == "/api/v1/accounts":
            size = int(q.get("page_size", 50))
            if size > w.d["max_page_size"]:
                return self._send(422, {"detail": [{"loc": ["query", "page_size"], "msg": "too large", "type": "value_error"}]})
            page = int(q.get("page", 1))
            rows = list(w.accounts.values())
            if q.get("q"):
                rows = [r for r in rows if q["q"].lower() in r["name"].lower()]
            for f in ("city", "state", "zip", "street", "parent_id"):
                if q.get(f):
                    rows = [r for r in rows if (r.get(f) or "").lower() == q[f].lower()]
            rows.sort(key=lambda r: r["name"])
            chunk = rows[(page - 1) * size: page * size]
            items = [w.render(r) for r in chunk]
            if w.d["envelope"] == "items":
                return self._send(200, {"items": items, "total": len(rows), "page": page, "page_size": size})
            return self._send(200, {"data": items, "meta": {"page": page, "page_size": size, "total": len(rows)}})
        if url.path.startswith("/api/v1/accounts/"):
            a = w.accounts.get(url.path.split("/")[-1])
            return self._send(200, w.render(a)) if a else self._send(404, {"detail": "Not found"})
        if url.path == "/api/v1/contacts":
            n = w.contacts.get(q.get("account_id", ""), 0)
            items = [{"id": f"003{i}", "account_id": q.get("account_id"), "name": f"Contact {i}"} for i in range(n)]
            return self._send(200, {"items": items, "total": n} if w.d["envelope"] == "items" else {"data": items})
        self._send(404, {"detail": "Not found"})

    def _read_json(self):
        n = int(self.headers.get("Content-Length") or 0)
        return json.loads(self.rfile.read(n) or b"{}")

    def do_POST(self):
        url = urlparse(self.path)
        if not self._auth():
            return
        w = self.world
        w.calls.append(("POST", self.path))
        if url.path != "/api/v1/accounts":
            return self._send(404, {"detail": "Not found"})
        canon, unknown = w.parse_body(self._read_json())
        if unknown or not canon.get("name"):
            return self._send(422, {"detail": f"bad fields {unknown}"})
        with w.lock:
            aid = w.new_id()
            rec = {**{k: "" for k in world.crm_accounts()[0]}, "lifetime_revenue": 0, "outstanding_ar": 0,
                   **canon, "id": aid}
            rec["status"] = rec.get("status") or "Active"
            w.accounts[aid] = rec
        self._send(201, w.render(rec))

    def do_PATCH(self):
        url = urlparse(self.path)
        if not self._auth():
            return
        w = self.world
        w.calls.append(("PATCH", self.path))
        aid = url.path.split("/")[-1]
        if aid not in w.accounts:
            return self._send(404, {"detail": "Not found"})
        if w.fail_patches > 0:
            w.fail_patches -= 1
            return self._send(500, {"detail": "boom"})
        canon, unknown = w.parse_body(self._read_json())
        if unknown:
            return self._send(422, {"detail": f"unknown fields {unknown}"})
        if "status" in canon and canon["status"] not in STATUSES:
            return self._send(422, {"detail": "bad status"})
        for ref in ("parent_id", "duplicate_of", "chow_current"):
            if canon.get(ref) and canon[ref] not in w.accounts:
                return self._send(422, {"detail": f"{ref} does not exist"})
        w.accounts[aid].update(canon)
        self._send(200, w.render(w.accounts[aid]))


def start(dialect: str = "A") -> tuple[ThreadingHTTPServer, World, str]:
    w = World(dialect)
    handler = type("BoundHandler", (Handler,), {"world": w})
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, w, f"http://127.0.0.1:{server.server_address[1]}"


def snapshot(w: World) -> dict:
    return copy.deepcopy(w.accounts)
