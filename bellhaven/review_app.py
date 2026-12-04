"""Local review app (standard library only): http://127.0.0.1:8765

Reviewer sees every proposed change with its evidence and the exact API calls it
would make, then approves (writes to the CRM via apply.py) or rejects (recorded,
never re-proposed). Nothing is written without an Approve click.
"""
from __future__ import annotations

import html
import json
import re
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Callable
from urllib.parse import parse_qs, quote, unquote, urlparse

from .apply import apply_proposal
from .config import Config
from .crm import CRMClient, FieldMap
from .matcher import KIND_LABELS
from .pipeline import run_pipeline
from .state import StateStore

KIND_ORDER = ["fix", "chow_split", "create", "duplicate", "chow_link", "orphan"]
TABS = [("open", "Open", {"pending", "stale", "failed"}), ("applied", "Applied", {"applied"}),
        ("rejected", "Rejected", {"rejected"}), ("all", "All", None)]

CSS = """
:root{--ink:#1d2330;--muted:#5d6678;--line:#e3e6ec;--bg:#f6f7f9;--card:#fff;--ok:#1f7a4d;--okbg:#e7f5ee;
--warn:#8a5a00;--warnbg:#fff4dc;--bad:#a8322d;--badbg:#fdecea;--accent:#2b59c3}
*{box-sizing:border-box}body{margin:0;font:14px/1.45 -apple-system,Segoe UI,Roboto,Helvetica,Arial,sans-serif;
color:var(--ink);background:var(--bg)}
header.top{background:#16213a;color:#fff;padding:12px 24px;display:flex;align-items:center;gap:20px;flex-wrap:wrap}
header.top h1{font-size:17px;margin:0;font-weight:600}header.top a{color:#c9d6ff;text-decoration:none}
header.top a.on{color:#fff;font-weight:600}header.top form{margin-left:auto}
main{max-width:1180px;margin:0 auto;padding:18px 24px 60px}
.flash{background:var(--okbg);border:1px solid #bfe3cf;padding:10px 14px;border-radius:8px;margin-bottom:14px}
.flash.err{background:var(--badbg);border-color:#f2c4c0}
.tabs{display:flex;gap:6px;margin:6px 0 14px;flex-wrap:wrap}.tabs a{padding:6px 12px;border-radius:999px;
background:#fff;border:1px solid var(--line);color:var(--ink);text-decoration:none}.tabs a.on{background:var(--ink);color:#fff}
.chips{display:flex;gap:6px;flex-wrap:wrap;margin-bottom:16px}.chip{font-size:12px;padding:3px 9px;border-radius:999px;
background:#fff;border:1px solid var(--line);color:var(--muted);text-decoration:none}.chip.on{border-color:var(--ink);color:var(--ink)}
.card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:16px 18px;margin-bottom:16px}
.card h2{font-size:16px;margin:6px 0 8px}.card h2 a{color:var(--ink);text-decoration:none}
.meta{display:flex;gap:6px;flex-wrap:wrap;align-items:center}
.pill{font-size:11.5px;padding:2px 8px;border-radius:999px;background:#eef1f6;color:#344055;font-weight:600}
.k-fix{background:#e8efff;color:#2448a0}.k-chow_split,.k-chow_link{background:#f3e8ff;color:#6b2bb0}
.k-create{background:#e7f5ee;color:#1f7a4d}.k-duplicate{background:#fff0e0;color:#9a4b00}.k-orphan{background:#fdecea;color:#a8322d}
.c-high{background:#e7f5ee;color:#1f7a4d}.c-medium{background:#fff4dc;color:#8a5a00}.c-low{background:#fdecea;color:#a8322d}
.s-pending{background:#eef1f6}.s-applied{background:var(--okbg);color:var(--ok)}.s-rejected{background:#eceff3;color:#5d6678}
.s-failed,.s-stale{background:var(--badbg);color:var(--bad)}
ul.reasons{margin:6px 0 10px 18px;padding:0}ul.reasons li{margin:2px 0}
.sop{background:#faf6ff;border:1px solid #e6d8fb;border-radius:8px;padding:8px 10px;margin:8px 0;color:#4b2580}
table.ev{border-collapse:collapse;width:100%;margin:8px 0;font-size:13px;table-layout:fixed}
table.ev th,table.ev td{border:1px solid var(--line);padding:5px 8px;text-align:left;vertical-align:top;word-wrap:break-word}
table.ev th{background:#f8f9fb;font-weight:600}table.ev th small{display:block;color:var(--muted);font-weight:400}
table.ev td.f{width:120px;color:var(--muted)}td.same{background:#eef8f2}td.variant{background:#f6f8e8}td.diff{background:#fff1ee}
details{margin:6px 0}summary{cursor:pointer;color:var(--accent)}pre{white-space:pre-wrap;word-break:break-word;background:#0f172a;color:#e2e8f0;padding:10px;
border-radius:8px;overflow:auto;font-size:12px}
.actions{display:flex;gap:10px;flex-wrap:wrap;margin-top:10px;align-items:center}
.actions form{display:flex;gap:6px}.actions input[type=text]{border:1px solid var(--line);border-radius:8px;padding:7px 9px;width:230px}
button{border:0;border-radius:8px;padding:8px 13px;font-weight:600;cursor:pointer}
.approve{background:var(--ok);color:#fff}.reject{background:#fff;border:1px solid #d6d9e0;color:var(--bad)}
.rerun{background:#2b59c3;color:#fff}.links{font-size:12.5px;color:var(--muted);margin-top:6px}.links a{color:var(--accent)}
.result{margin-top:10px;padding:8px 10px;border-radius:8px;background:var(--okbg);font-size:13px}
.result.err{background:var(--badbg)}.muted{color:var(--muted)}
table.rep{border-collapse:collapse;width:100%;background:#fff;font-size:13px}table.rep th,table.rep td{border:1px solid var(--line);
padding:6px 8px;text-align:left;vertical-align:top}table.rep th{background:#f8f9fb}
.stat{display:inline-block;background:#fff;border:1px solid var(--line);border-radius:10px;padding:10px 14px;margin:0 8px 8px 0}
.stat b{font-size:20px;display:block}
"""


def esc(v) -> str:
    return html.escape("" if v is None else str(v))


class ReviewApp:
    def __init__(self, cfg: Config, store: StateStore, crm: CRMClient | None = None,
                 run_fn: Callable[[], dict] | None = None):
        self.cfg = cfg
        self.store = store
        self.crm = crm or CRMClient(cfg.api_url, cfg.token)
        self.run_fn = run_fn or (lambda: run_pipeline(cfg, store, self.crm, log=lambda m: None))
        fm = store.load().get("field_map")
        if fm:
            self.crm.fieldmap = FieldMap.from_dict(fm)
        store.recover_interrupted()

    # ------------------------------------------------------------ rendering helpers
    def page(self, title: str, body: str, active: str = "queue", msg: str = "", err: bool = False) -> str:
        nav = "".join(f'<a href="{href}" class="{"on" if key == active else ""}">{label}</a>'
                      for key, href, label in [("queue", "/", "Review queue"), ("report", "/report", "Matching report")])
        flash = f'<div class="flash{" err" if err else ""}">{esc(msg)}</div>' if msg else ""
        return f"""<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>{esc(title)}</title><style>{CSS}</style></head><body>
<header class="top"><h1>Bellhaven &rarr; CRM ownership review</h1>{nav}
<form method="post" action="/run" onsubmit="this.querySelector('button').innerText='Running...';">
<button class="rerun" title="Scrape the website and re-match; never writes to the CRM">Re-run pipeline</button></form></header>
<main>{flash}{body}</main></body></html>"""

    def api_preview(self, rec: dict) -> str:
        fm = FieldMap.from_dict(self.store.load().get("field_map"))
        lines = []
        for op in rec.get("ops", []):
            fields = dict(op.get("fields", {}))
            if "note_append" in fields:
                fields["note"] = "(existing note) + " + fields.pop("note_append")
            body = fm.to_api({k: ("<id of new account>" if v == "$new" else v) for k, v in fields.items()})
            if op["op"] == "create":
                lines.append(f"POST {self.cfg.api_url}/accounts\n{json.dumps(body, indent=2)}")
            else:
                target = "<id of new account>" if op["account_id"] == "$new" else op["account_id"]
                lines.append(f"PATCH {self.cfg.api_url}/accounts/{target}\n{json.dumps(body, indent=2)}")
        return "\n\n".join(lines)

    def card(self, rec: dict, expanded: bool = False) -> str:
        key = rec["key"]
        qkey = quote(key, safe="")
        status = rec.get("status", "pending")
        sop_text = (rec.get("sop") or {}).get("explanation")
        reasons = "".join(f"<li>{esc(r)}</li>" for r in rec.get("reasons", []) if r != sop_text)
        sop = f'<div class="sop"><b>Billing SOP</b> &middot; {esc(rec["sop"]["explanation"])}</div>' if rec.get("sop") else ""

        ev = rec.get("evidence") or {}
        head = "".join(f"<th>{esc(c['label'])}<small>{esc(c.get('sub', ''))}</small></th>" for c in ev.get("columns", []))
        rows = "".join(
            "<tr><td class='f'>" + esc(r["field"]) + "</td>" +
            "".join(f"<td class='{esc(c.get('status', ''))}'>{esc(c.get('value', ''))}</td>" for c in r["cells"]) + "</tr>"
            for r in ev.get("rows", []))
        evidence = f"<table class='ev'><tr><th style='width:120px'>Field</th>{head}</tr>{rows}</table>" if head else ""

        links = []
        if rec.get("website"):
            links.append(f'<a href="{esc(rec["website"]["url"])}" target="_blank">Website page</a>')
        for a in rec.get("accounts", []):
            links.append(f'<a href="{esc(self.cfg.account_link(a["id"]))}" target="_blank">CRM: {esc(a["name"])}</a>')
        result = rec.get("result") or {}
        for ref, aid in (result.get("created_ids") or {}).items():
            links.append(f'<a href="{esc(self.cfg.account_link(aid))}" target="_blank">CRM: new account {esc(aid)}</a>')

        res_html = ""
        if status == "applied":
            res_html = (f"<div class='result'><b>Written to CRM</b> {esc(result.get('applied_at'))} by "
                        f"{esc((rec.get('decision') or {}).get('by'))}. " + esc("; ".join(result.get("log", []))) + "</div>")
        elif status in ("failed", "stale"):
            res_html = f"<div class='result err'><b>{status.title()}:</b> {esc(result.get('error'))}</div>"
        elif status == "rejected":
            d = rec.get("decision") or {}
            res_html = f"<div class='result' style='background:#eceff3'>Rejected by {esc(d.get('by'))} {esc(d.get('at'))}" + (
                f": {esc(d.get('note'))}" if d.get("note") else "") + "</div>"

        actions = ""
        if status in ("pending", "failed"):
            label = "Retry write" if status == "failed" else "Approve &amp; write to CRM"
            actions = f"""<div class="actions">
<form method="post" action="/p/{qkey}/approve"><input type="text" name="note" placeholder="Optional note">
<button class="approve">{label}</button></form>
<form method="post" action="/p/{qkey}/reject"><input type="text" name="note" placeholder="Reason for rejecting">
<button class="reject">Reject</button></form></div>"""
        elif status == "stale":
            actions = "<div class='actions muted'>The CRM changed since this was proposed. Re-run the pipeline to re-plan it.</div>"
        elif status == "rejected":
            actions = f"""<div class="actions"><form method="post" action="/p/{qkey}/reopen">
<input type="text" name="note" placeholder="Why reopen?"><button class="reject" style="color:var(--ink)">Reopen</button></form></div>"""

        api = self.api_preview(rec)
        return f"""<article class="card" id="{esc(key)}">
<div class="meta"><span class="pill k-{esc(rec['kind'])}">{esc(KIND_LABELS.get(rec['kind'], rec['kind']))}</span>
<span class="pill c-{esc(rec.get('confidence'))}">{esc(rec.get('confidence'))} confidence</span>
<span class="pill s-{esc(status)}">{esc(status)}</span></div>
<h2><a href="/p/{qkey}">{esc(rec['title'])}</a></h2>
<ul class="reasons">{reasons}</ul>{sop}{evidence}
<details{' open' if expanded else ''}><summary>{'API calls made' if status == 'applied' else 'Exact API calls this will make'}</summary><pre>{esc(api)}</pre></details>
<div class="links">{' &middot; '.join(links)}</div>{res_html}{actions}</article>"""

    # ------------------------------------------------------------ pages
    def queue_page(self, query: dict) -> str:
        tab = query.get("tab", ["open"])[0]
        kind = query.get("kind", [""])[0]
        recs = list(self.store.load()["proposals"].values())
        allowed = next((s for k, _, s in TABS if k == tab), None)
        visible = [r for r in recs if (allowed is None or r["status"] in allowed) and r["status"] != "superseded"]
        counts = {k: sum(1 for r in recs if s is None and r["status"] != "superseded" or (s and r["status"] in s))
                  for k, _, s in TABS}
        tabs = "".join(f'<a class="{"on" if k == tab else ""}" href="/?tab={k}">{label} ({counts[k]})</a>'
                       for k, label, _ in TABS)
        kinds = sorted({r["kind"] for r in visible}, key=KIND_ORDER.index)
        chips = f'<a class="chip {"on" if not kind else ""}" href="/?tab={tab}">all types</a>' + "".join(
            f'<a class="chip {"on" if kind == k else ""}" href="/?tab={tab}&kind={k}">{esc(KIND_LABELS[k])} '
            f'({sum(1 for r in visible if r["kind"] == k)})</a>' for k in kinds)
        if kind:
            visible = [r for r in visible if r["kind"] == kind]
        visible.sort(key=lambda r: (KIND_ORDER.index(r["kind"]) if r["kind"] in KIND_ORDER else 99, r["title"]))
        cards = "".join(self.card(r) for r in visible) or "<p class='muted'>Nothing here. Run the pipeline or switch tabs.</p>"
        intro = ("<p class='muted'>Each card is one proposed CRM change with its evidence. Approve writes it to the "
                 "CRM through the API; Reject records the decision so it is never proposed again.</p>")
        return f"<div class='tabs'>{tabs}</div>{intro}<div class='chips'>{chips}</div>{cards}"

    def report_page(self) -> str:
        try:
            rep = json.loads(self.cfg.last_run_path.read_text(encoding="utf-8"))
        except (FileNotFoundError, ValueError):
            return "<p>No run yet. Click <b>Re-run pipeline</b>.</p>"
        site, stats = rep["site"], rep["stats"]
        claims = "; ".join(f"{c['text']} ({esc(urlparse(c['page']).path or '/')})" for c in site.get("count_claims", []))
        boxes = "".join(f"<span class='stat'><b>{esc(v)}</b>{esc(k)}</span>" for k, v in [
            ("communities on website", site["found"]), ("CRM accounts", rep["crm"]["accounts"]),
            ("CRM accounts under Bellhaven but not on site", stats.get("orphans", 0))] +
            list(stats.get("by_classification", {}).items()))
        outside = ", ".join(site.get("linked_only_outside_directory") or []) or "none"
        recs = self.store.load()["proposals"]

        def plinks(keys):
            return "<br>".join(f'<a href="/p/{quote(k, safe="")}">{esc(recs[k]["status"] if k in recs else "?")}: '
                               f'{esc(recs[k]["title"] if k in recs else k)}</a>' for k in keys)

        loc_rows = "".join(
            f"<tr><td><a href='{esc(l['url'])}' target='_blank'>{esc(l['name'])}</a></td><td>{esc(l['city'])}, {esc(l['state'])}</td>"
            f"<td>{esc(l['classification'])}</td><td>{'<br>'.join(esc(a['name']) + ' <span class=muted>(' + esc(a['role']) + ')</span>' for a in l['accounts'])}</td>"
            f"<td>{plinks(l['proposals'])}</td></tr>" for l in rep["locations"])
        orph_rows = "".join(
            f"<tr><td>{esc(o['name'])}</td><td>{esc(o['city'])}, {esc(o['state'])}</td><td>{esc(o['classification'])}</td>"
            f"<td>{plinks(o['proposals'])}</td></tr>" for o in rep["orphans"]) or "<tr><td colspan=4>None</td></tr>"
        return f"""<p class='muted'>Last run {esc(rep['run_at'])}. Pages crawled: {esc(site['pages_crawled'])}.
Site count claims: {claims or 'n/a'}. Linked only outside the directory: <b>{esc(outside)}</b>.</p>
<div>{boxes}</div><h3>Website communities</h3>
<table class='rep'><tr><th>Community</th><th>City</th><th>Result</th><th>CRM account(s)</th><th>Proposals</th></tr>{loc_rows}</table>
<h3>CRM accounts under Bellhaven that are not on the website</h3>
<table class='rep'><tr><th>Account</th><th>City</th><th>Result</th><th>Proposals</th></tr>{orph_rows}</table>"""

    # ------------------------------------------------------------ actions
    def approve(self, key: str, note: str) -> tuple[str, bool]:
        rec = apply_proposal(self.store, self.crm, key, self.cfg.reviewer, note)
        status = rec.get("status")
        if status == "applied":
            return "Approved and written to the CRM.", False
        return f"Not applied ({status}): {(rec.get('result') or {}).get('error', '')}", True

    def reject(self, key: str, note: str) -> tuple[str, bool]:
        self.store.reject(key, self.cfg.reviewer, note)
        return "Rejected. It won't be proposed again.", False

    def reopen(self, key: str, note: str) -> tuple[str, bool]:
        self.store.reopen(key, self.cfg.reviewer, note)
        return "Reopened: back in the queue for a new decision.", False

    def rerun(self) -> tuple[str, bool]:
        rep = self.run_fn()
        led = rep.get("ledger", {})
        return (f"Pipeline run complete: {rep['site']['found']} communities, {led.get('new', 0)} new proposals, "
                f"{led.get('skipped_decided', 0)} already decided, {led.get('superseded', 0)} no longer needed."), False

    # ------------------------------------------------------------ server
    def handler(self):
        app = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, fmt, *args):  # quieter console
                pass

            def send_html(self, body: str, status: int = 200):
                data = body.encode("utf-8")
                self.send_response(status)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def redirect(self, location: str):
                self.send_response(303)
                self.send_header("Location", location)
                self.end_headers()

            def do_GET(self):
                url = urlparse(self.path)
                q = parse_qs(url.query)
                msg, err = q.get("msg", [""])[0], q.get("err", [""])[0] == "1"
                try:
                    if url.path == "/":
                        self.send_html(app.page("Review queue", app.queue_page(q), "queue", msg, err))
                    elif url.path == "/report":
                        self.send_html(app.page("Matching report", app.report_page(), "report", msg, err))
                    elif url.path.startswith("/p/"):
                        key = unquote(url.path[3:])
                        rec = app.store.get(key)
                        if not rec:
                            return self.send_html(app.page("Not found", "<p>Unknown proposal.</p>"), 404)
                        body = app.card(rec, expanded=True) + '<p><a href="/">&larr; Back to queue</a></p>'
                        self.send_html(app.page(rec["title"], body, "queue", msg, err))
                    elif url.path == "/healthz":
                        self.send_html("ok")
                    else:
                        self.send_html(app.page("Not found", "<p>Not found.</p>"), 404)
                except Exception:
                    self.send_html(app.page("Error", f"<pre>{esc(traceback.format_exc())}</pre>"), 500)

            def do_POST(self):
                url = urlparse(self.path)
                length = int(self.headers.get("Content-Length") or 0)
                form = parse_qs(self.rfile.read(length).decode("utf-8")) if length else {}
                note = form.get("note", [""])[0].strip()
                try:
                    m = re.match(r"^/p/(.+)/(approve|reject|reopen)$", url.path)
                    if m:
                        key = unquote(m.group(1))
                        action = {"approve": app.approve, "reject": app.reject, "reopen": app.reopen}[m.group(2)]
                        msg, err = action(key, note)
                        target = f"/p/{quote(key, safe='')}" if m.group(2) != "reject" else "/"
                        return self.redirect(f"{target}?msg={quote(msg)}&err={int(err)}")
                    if url.path == "/run":
                        msg, err = app.rerun()
                        return self.redirect(f"/?msg={quote(msg)}&err={int(err)}")
                    self.send_html(app.page("Not found", "<p>Not found.</p>"), 404)
                except Exception as exc:
                    self.redirect(f"/?msg={quote('Error: ' + str(exc))}&err=1")

        return Handler

    def serve(self) -> None:
        server = ThreadingHTTPServer((self.cfg.host, self.cfg.port), self.handler())
        print(f"Review app running at http://{self.cfg.host}:{self.cfg.port}  (Ctrl+C to stop)")
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            server.server_close()
