"""End-to-end: scrape -> match -> review -> apply -> re-run, against the local mock sandbox."""
import tempfile
import threading
import unittest
import urllib.error
import urllib.parse
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

from bellhaven.apply import apply_proposal
from bellhaven.config import Config
from bellhaven.crm import CRMClient
from bellhaven.pipeline import run_pipeline
from bellhaven.review_app import ReviewApp
from bellhaven.state import StateStore
from tests import mock_server, world
from tests.world import CT, MS, P

QUIET = lambda *_: None  # noqa: E731


def make_env(dialect="A"):
    server, w, base = mock_server.start(dialect)
    d = Path(tempfile.mkdtemp())
    cfg = Config(site_url=base, api_url=base + "/api/v1", crm_browser_url=base + "/crm", token=mock_server.TOKEN,
                 data_dir=d, parent_name="Bellhaven Senior Living", parent_id_override="", reviewer="tester",
                 host="127.0.0.1", port=0)
    return server, w, cfg, StateStore(cfg.state_path)


def summarize(proposals):
    """Turn proposals into the (subject, target) shape used by world.EXPECTED."""
    out = {}
    for p in proposals:
        op = [o for o in p["ops"] if o["op"] in ("create", "update")][-1]
        f = op["fields"]
        if p["kind"] == "fix":
            target = "+".join(k for k in ("name", "parent") if (k if k == "name" else "parent_id") in f)
            subject = op["account_id"]
        elif p["kind"] == "chow_split":
            subject, target = op["account_id"], "new"
        elif p["kind"] == "create":
            subject, target = p["website"]["slug"], "new"
        elif p["kind"] == "duplicate":
            subject, target = op["account_id"], f["duplicate_of"]
        elif p["kind"] == "chow_link":
            subject, target = op["account_id"], f["chow_current"]
        else:
            subject, target = op["account_id"], f["status"]
        out.setdefault(p["kind"], set()).add((subject, target))
    return out


class PipelineTests(unittest.TestCase):
    dialect = "A"

    def setUp(self):
        self.server, self.w, self.cfg, self.store = make_env(self.dialect)
        self.crm = CRMClient(self.cfg.api_url, self.cfg.token)

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()

    def run_once(self):
        return run_pipeline(self.cfg, self.store, self.crm, log=QUIET)

    def pending(self):
        return [r for r in self.store.load()["proposals"].values() if r["status"] == "pending"]

    def test_proposals_match_expected_and_nothing_is_written(self):
        before = mock_server.snapshot(self.w)
        self.run_once()
        self.assertEqual(summarize(self.pending()), world.EXPECTED)
        self.assertEqual(mock_server.snapshot(self.w), before, "a pipeline run must never write")
        self.assertFalse([c for c in self.w.calls if c[0] in ("POST", "PATCH")])

    def test_approve_everything_then_rerun_is_clean(self):
        before = mock_server.snapshot(self.w)
        self.run_once()
        for rec in self.pending():
            res = apply_proposal(self.store, self.crm, rec["key"], "tester")
            self.assertEqual(res["status"], "applied", (rec["title"], res.get("result")))
        acc = self.w.accounts

        # Re-parents (Lima has revenue but no AR -> direct; Findlay had no parent)
        self.assertEqual(acc["001LGFPBJY4N9MB6KL"]["parent_id"], P)
        self.assertEqual(acc["001UKEFGADQ8YCZ4YM"]["parent_id"], P)
        # Renames
        self.assertEqual(acc["0017MN2JYAJBDS8WQZ"]["name"], "Bellhaven Willow Creek")
        self.assertEqual(acc["001RJU1X4NBWC1Q0G7"]["name"], "Bellhaven of Chagrin Falls")
        self.assertEqual(acc["0013NUZQHQUEZ8DXEG"]["name"], "Bellhaven of Chesterton")
        self.assertEqual((acc["001H1JMVZWP46D5VUF"]["name"], acc["001H1JMVZWP46D5VUF"]["parent_id"]),
                         ("Bellhaven of Zanesville", P))
        # Kettering: one survivor renamed + re-parented, two duplicates retired
        self.assertEqual((acc["0016KTS1UAWBRXS09J"]["name"], acc["0016KTS1UAWBRXS09J"]["parent_id"]),
                         ("Bellhaven of Kettering", P))
        for loser in ("001WR41PYNWXCAE2X4", "001B7XZAA3AFALS9GP"):
            self.assertEqual((acc[loser]["duplicate_of"], acc[loser]["status"]), ("0016KTS1UAWBRXS09J", "Inactive"))
        # CHOW (revenue AND open AR): old account untouched except chow link, new account under Bellhaven
        for old_id, name in (("001A34WFSUYHCRBLFT", "Bellhaven of Marietta"), ("001U6RW32TY0WSXZZB", "Bellhaven of Tiffin")):
            old = acc[old_id]
            self.assertEqual(old["parent_id"], CT)
            self.assertEqual(old["status"], "Active")
            self.assertEqual({k: v for k, v in old.items() if k != "chow_current"},
                             {k: v for k, v in before[old_id].items() if k != "chow_current"})
            new = acc[old["chow_current"]]
            self.assertEqual((new["name"], new["parent_id"], new["status"]), (name, P, "Active"))
        # Sold facility: CHOW link to the existing Millstone record, nothing else touched
        sandusky = acc["001SXSF4ELF0Z2LGDM"]
        self.assertEqual(sandusky["chow_current"], "0017JP8Z1UQ763BVK3")
        self.assertEqual((sandusky["parent_id"], sandusky["status"]), (P, "Active"))
        self.assertEqual(acc["0017JP8Z1UQ763BVK3"]["parent_id"], MS)
        # Orphans flagged, parent unchanged
        for oid in ("00116ETS45BL7DTQP7", "0016PVXH4B25HWR7QE"):
            self.assertEqual((acc[oid]["status"], acc[oid]["parent_id"]), ("Needs Review", P))
            self.assertIn("bellhaven-sync", acc[oid]["note"])
        # New communities created under Bellhaven
        names = {a["name"]: a for a in acc.values() if a["id"] not in before}
        for n in ("Bellhaven of Batavia", "Bellhaven of Carlisle", "Amberly Manor", "Bellhaven at Union Square",
                  "Bellhaven of Marietta", "Bellhaven of Tiffin"):
            self.assertEqual(names[n]["parent_id"], P, n)
        self.assertEqual(len(acc) - len(before), 6)
        # Look-alikes untouched
        for keep in ("001GNU41AVXZRLLJ9P", "0015D74ZLRY810RGY5", "0019M1Z45PGV2DJ971", "001AQGPZ5G5VRES536"):
            self.assertEqual(acc[keep], before[keep])
        # Exactly the expected set of existing accounts changed
        changed = {k for k in before if acc[k] != before[k]}
        expected_changed = {s for kind, pairs in world.EXPECTED.items() if kind != "create" for s, _ in pairs}
        self.assertEqual(changed, expected_changed)

        # Re-run: CRM now agrees with the website -> nothing to propose
        rep = self.run_once()
        self.assertEqual(self.pending(), [])
        self.assertEqual(rep["stats"]["proposals_by_kind"], {})
        classes = {row["classification"].split(" (")[0] for row in rep["locations"]}
        self.assertEqual(classes, {"Confident match"})

    def test_rejected_items_are_not_reproposed(self):
        self.run_once()
        key = "orphan:0016PVXH4B25HWR7QE"
        self.store.reject(key, "tester", "Coldwater confirmed closed by phone; handle manually")
        n_pending = len(self.pending())
        self.run_once()
        self.run_once()
        self.assertEqual(self.store.get(key)["status"], "rejected")
        self.assertEqual(len(self.pending()), n_pending)

    def test_reopen_after_reject(self):
        self.run_once()
        key = "orphan:0016PVXH4B25HWR7QE"
        self.store.reject(key, "tester", "demo")
        self.run_once()
        self.store.reopen(key, "tester", "changed my mind")
        self.assertEqual(apply_proposal(self.store, self.crm, key, "tester")["status"], "applied")
        self.assertEqual([h["action"] for h in self.store.get(key)["history"]], ["reject", "reopen", "approve"])

    def test_silently_ignored_write_is_caught(self):
        self.run_once()
        key = "orphan:00116ETS45BL7DTQP7"
        original = mock_server.World.parse_body
        mock_server.World.parse_body = lambda w, body: ({k: v for k, v in original(w, body)[0].items()
                                                         if k != "status"}, [])
        try:
            res = apply_proposal(self.store, self.crm, key, "tester")
        finally:
            mock_server.World.parse_body = original
        self.assertEqual(res["status"], "failed")
        self.assertIn("reading it back", res["result"]["error"])

    def test_stale_proposal_writes_nothing(self):
        self.run_once()
        key = next(r["key"] for r in self.pending() if r["title"].startswith("Re-parent: Bellhaven Crossings of Lima"))
        self.w.accounts["001LGFPBJY4N9MB6KL"]["parent_id"] = P  # someone fixed it by hand meanwhile
        calls = len(self.w.calls)
        res = apply_proposal(self.store, self.crm, key, "tester")
        self.assertEqual(res["status"], "stale")
        self.assertFalse([c for c in self.w.calls[calls:] if c[0] in ("POST", "PATCH")])
        self.run_once()
        self.assertEqual(self.store.get(key)["status"], "superseded")

    def test_failed_apply_resumes_without_duplicate_create(self):
        self.run_once()
        key = "chow:001U6RW32TY0WSXZZB:" + P
        self.w.fail_patches = 3  # outlasts the client's automatic retries
        res = apply_proposal(self.store, self.crm, key, "tester")
        self.assertEqual(res["status"], "failed")
        self.assertIn("HTTP 500", res["result"]["error"])
        count = len(self.w.accounts)
        res = apply_proposal(self.store, self.crm, key, "tester")
        self.assertEqual(res["status"], "applied")
        self.assertEqual(len(self.w.accounts), count, "retry must not create a second account")
        self.assertEqual(self.w.accounts["001U6RW32TY0WSXZZB"]["chow_current"], res["result"]["created_ids"]["new"])

    def test_transient_server_error_is_retried(self):
        self.run_once()
        key = "orphan:00116ETS45BL7DTQP7"
        self.w.fail_patches = 1
        self.assertEqual(apply_proposal(self.store, self.crm, key, "tester")["status"], "applied")

    def test_double_apply_is_refused(self):
        self.run_once()
        key = self.pending()[0]["key"]
        apply_proposal(self.store, self.crm, key, "tester")
        with self.assertRaises(ValueError):
            apply_proposal(self.store, self.crm, key, "tester")


class PipelineTestsDialectB(PipelineTests):
    """Same tests, different field names / envelope / page-size cap / money format."""
    dialect = "B"


class ReviewAppTests(unittest.TestCase):
    def setUp(self):
        self.server, self.w, self.cfg, self.store = make_env("A")
        self.app = ReviewApp(self.cfg, self.store)
        run_pipeline(self.cfg, self.store, self.app.crm, log=QUIET)
        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), self.app.handler())
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()
        self.base = f"http://127.0.0.1:{self.httpd.server_address[1]}"

    def tearDown(self):
        self.httpd.shutdown()
        self.httpd.server_close()
        self.server.shutdown()
        self.server.server_close()

    def get(self, path):
        with urllib.request.urlopen(self.base + path) as r:
            return r.read().decode()

    def post(self, path, **form):
        data = urllib.parse.urlencode(form).encode()
        with urllib.request.urlopen(urllib.request.Request(self.base + path, data=data, method="POST")) as r:
            return r.geturl(), r.read().decode()

    def test_queue_approve_reject_report(self):
        html = self.get("/")
        self.assertIn("Change of ownership: Bellhaven of Tiffin", html)
        self.assertIn("Exact API calls this will make", html)
        self.assertIn("billing_street", html)  # API preview uses the detected field names

        key = "fix:" + next(k.split(":", 1)[1] for k in self.store.load()["proposals"] if k.startswith("fix:0017MN2JYAJBDS8WQZ"))
        url, body = self.post(f"/p/{urllib.parse.quote(key, safe='')}/approve", note="matches 8060 Willow Creek")
        self.assertIn("Written to CRM", body)
        self.assertEqual(self.w.accounts["0017MN2JYAJBDS8WQZ"]["name"], "Bellhaven Willow Creek")
        self.assertEqual(self.store.get(key)["decision"]["note"], "matches 8060 Willow Creek")

        rkey = "orphan:0016PVXH4B25HWR7QE"
        self.post(f"/p/{urllib.parse.quote(rkey, safe='')}/reject", note="needs a phone call first")
        self.assertEqual(self.store.get(rkey)["status"], "rejected")
        self.assertEqual(self.w.accounts["0016PVXH4B25HWR7QE"]["status"], "Active")

        report = self.get("/report")
        self.assertIn("Bellhaven Meadows of Findlay", report)
        self.assertIn("bellhaven-meadows-of-findlay", report)

        url, body = self.post("/run")
        self.assertIn("Pipeline run complete", urllib.parse.unquote(url))
        self.assertEqual(self.store.get(rkey)["status"], "rejected")


if __name__ == "__main__":
    unittest.main()
