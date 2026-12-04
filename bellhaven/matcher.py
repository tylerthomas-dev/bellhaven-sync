"""Match website communities to CRM accounts and turn every discrepancy into a proposal.

Nothing here writes to the CRM. Output = proposals (each with evidence and the exact
API operations it would run) + a per-community report. Writes only happen in apply.py
after a reviewer approves a proposal.

Matching rules
  1. Gate on state; an account in another state is never the same facility.
  2. Street address is identity. Same normalized street (3313 Wilmington Pk ==
     3313 Wilmington Pike) + same city or ZIP = same facility, whatever it's called.
     A *different* street number in the same city vetoes the match even if the
     names look alike ("Union Square Senior Living" at 240 Market St is not
     "Bellhaven at Union Square" at 118 Union Square Dr).
  3. Only when the CRM record has no street do we fall back to city + name similarity.
  4. Every CRM record that matches the same community is the same facility; one
     survivor is chosen and the rest become duplicates (or CHOW links, per the SOP).
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from datetime import date
from typing import Callable

from .crm import Account
from .normalize import (care_compatible, compare_streets, money, name_similarity, names_equivalent,
                        norm_city, norm_phone, norm_state, primary_crm_care_type, zip5)
from .scraper import Location
from .sop import billing_decision

TOOL = "bellhaven-sync"

KIND_LABELS = {
    "fix": "Fix existing account",
    "chow_split": "Change of ownership (billing SOP)",
    "create": "Add missing community",
    "duplicate": "Mark duplicate",
    "chow_link": "Link CHOW predecessor",
    "orphan": "Not on website: flag for review",
}

SURVIVOR_REASONS = [
    "is already under the correct parent",
    "is Active",
    "has no open-AR billing lock",
    "agrees more with the website (name / street / phone)",
    "has more contacts attached",
    "has more revenue history",
    "is the more complete record",
    "wins the deterministic tie-break (lowest record id)",
]


@dataclass
class Signal:
    account: Account
    kind: str | None          # "address" | "name_city" | None (no match)
    score: float
    street: str               # exact | fuzzy | mismatch | unknown
    same_city: bool
    same_zip: bool
    same_state: bool | None
    name_sim: float
    care_ok: bool | None
    veto: str = ""


def score_pair(loc: Location, acct: Account) -> Signal:
    same_state = None
    if loc.state and acct.state:
        same_state = norm_state(loc.state) == norm_state(acct.state)
    street = compare_streets(loc.street, acct.street)
    same_city = bool(loc.city and acct.city and norm_city(loc.city) == norm_city(acct.city))
    same_zip = bool(zip5(loc.zip) and zip5(loc.zip) == zip5(acct.zip))
    sim = name_similarity(loc.name, acct.name)
    sig = Signal(acct, None, 0.0, street, same_city, same_zip, same_state, sim,
                 care_compatible(loc.care_offerings, acct.care_type))
    local = same_city or same_zip
    if same_state is False:
        sig.veto = "different state"
    elif street == "mismatch":
        sig.veto = "same city, different street address" if local else "different address"
    elif street in ("exact", "fuzzy"):
        if local:
            sig.kind = "address"
            sig.score = (0.95 if street == "exact" else 0.88) + 0.05 * sim
        else:
            sig.veto = "same street name but different city/ZIP"
    elif local and sim >= 0.6:
        sig.kind = "name_city"
        sig.score = 0.5 + 0.3 * sim
    elif local:
        sig.veto = "same city, different name, no street on CRM record"
    return sig


def accounts_same_place(a: Account, b: Account) -> bool:
    if norm_state(a.state) and norm_state(b.state) and norm_state(a.state) != norm_state(b.state):
        return False
    local = (norm_city(a.city) and norm_city(a.city) == norm_city(b.city)) or (zip5(a.zip) and zip5(a.zip) == zip5(b.zip))
    return bool(local) and compare_streets(a.street, b.street) in ("exact", "fuzzy")


def website_agreement(acct: Account, loc: Location) -> int:
    pts = int(names_equivalent(acct.name, loc.name))
    pts += int(bool(acct.street) and acct.street.strip().lower() == loc.street.strip().lower())
    pts += int(bool(norm_phone(acct.phone)) and norm_phone(acct.phone) == norm_phone(loc.phone))
    return pts


def completeness(acct: Account) -> int:
    return sum(bool(getattr(acct, f)) for f in ("street", "city", "state", "zip", "phone", "care_type"))


def survivor_key(acct: Account, loc: Location, parent_id: str, contacts: dict[str, int | None]) -> tuple:
    """Lower sorts first. One function, so the survivor policy is easy to read and change."""
    return (
        0 if acct.parent_id == parent_id else 1,
        0 if acct.status == "Active" else 1,
        1 if billing_decision(acct).locked else 0,
        -website_agreement(acct, loc),
        -(contacts.get(acct.id) or 0),
        -acct.lifetime_revenue,
        -completeness(acct),
        acct.id,
    )


def _why_survivor(s_key: tuple, l_key: tuple) -> str:
    for i, (a, b) in enumerate(zip(s_key, l_key)):
        if a != b:
            return SURVIVOR_REASONS[i]
    return SURVIVOR_REASONS[-1]


def _fp(obj) -> str:
    return hashlib.sha1(json.dumps(obj, sort_keys=True, default=str).encode()).hexdigest()[:10]


@dataclass
class MatchOutput:
    proposals: list[dict] = field(default_factory=list)
    locations: list[dict] = field(default_factory=list)
    orphans: list[dict] = field(default_factory=list)
    stats: dict = field(default_factory=dict)


class Reconciler:
    def __init__(self, locations: list[Location], accounts: list[Account], parent_id: str,
                 contact_counter: Callable[[str], int | None] | None = None, today: str | None = None,
                 site_url: str = ""):
        self.locations = locations
        self.accounts = accounts
        self.parent_id = parent_id
        self.today = today or date.today().isoformat()
        self.site_url = site_url
        self.by_id = {a.id: a for a in accounts}
        referenced = {a.parent_id for a in accounts if a.parent_id}
        self.parent_names = {pid: self._clean_parent_name(self.by_id[pid].name)
                             for pid in referenced if pid in self.by_id}
        self.facilities = [a for a in accounts if a.id != parent_id and a.id not in referenced]
        self.pool = [a for a in self.facilities if not a.retired]
        self._contact_counter = contact_counter
        self.contacts: dict[str, int | None] = {}
        self.outside_directory: set[str] = set()
        self.out = MatchOutput()

    # ------------------------------------------------------------ helpers
    @staticmethod
    def _clean_parent_name(name: str) -> str:
        return name.replace("(Parent Account)", "").strip()

    def parent_name(self, pid: str) -> str:
        if not pid:
            return "(none)"
        if pid in self.parent_names:
            return self.parent_names[pid]
        return self._clean_parent_name(self.by_id[pid].name) if pid in self.by_id else pid

    def contact_count(self, acct: Account) -> int | None:
        if acct.id not in self.contacts:
            self.contacts[acct.id] = self._contact_counter(acct.id) if self._contact_counter else None
        return self.contacts[acct.id]

    def note(self, text: str) -> str:
        return f"[{TOOL} {self.today}] {text}"

    def snapshot(self, acct: Account) -> dict:
        snap = acct.snapshot()
        snap["parent_name"] = self.parent_name(acct.parent_id)
        snap["contacts"] = self.contacts.get(acct.id)
        return snap

    def new_account_fields(self, loc: Location, note: str) -> dict:
        return {
            "name": loc.name, "parent_id": self.parent_id, "street": loc.street, "city": loc.city,
            "state": loc.state, "zip": loc.zip, "phone": loc.phone,
            "care_type": primary_crm_care_type(loc.care_offerings), "status": "Active", "note": note,
        }

    def evidence(self, loc: Location | None, accts: list[Account]) -> dict:
        columns = ([{"label": "Website", "sub": loc.url}] if loc else []) + [
            {"label": a.name, "sub": a.id, "account_id": a.id} for a in accts]
        rows = []

        def cell(value, status=""):
            return {"value": value, "status": status}

        def cmp_eq(w, c, norm=lambda x: (x or "").strip().lower()):
            if not w or not c:
                return ""
            return "same" if norm(w) == norm(c) else "diff"

        specs = [
            ("Name", loc.name if loc else None, lambda a: a.name,
             lambda w, a: "" if not w else ("same" if w == a.name else "variant" if names_equivalent(w, a.name) else "diff")),
            ("Street", loc.street if loc else None, lambda a: a.street,
             lambda w, a: {"exact": "same" if (w or "").strip().lower() == a.street.strip().lower() else "variant",
                           "fuzzy": "variant", "mismatch": "diff"}.get(compare_streets(w, a.street), "")),
            ("City", loc.city if loc else None, lambda a: a.city, lambda w, a: cmp_eq(w, a.city, norm_city)),
            ("State", loc.state if loc else None, lambda a: a.state, lambda w, a: cmp_eq(w, a.state, norm_state)),
            ("ZIP", loc.zip if loc else None, lambda a: a.zip, lambda w, a: cmp_eq(w, a.zip, zip5)),
            ("Care", ", ".join(loc.care_offerings) if loc else None, lambda a: a.care_type,
             lambda w, a: {True: "same", False: "diff", None: ""}[care_compatible(loc.care_offerings, a.care_type)] if loc else ""),
            ("Phone", loc.phone if loc else None, lambda a: a.phone,  # informational only, not used to match
             lambda w, a: "same" if cmp_eq(w, a.phone, norm_phone) == "same" else ""),
            ("Parent", "Bellhaven Senior Living (operator website)" if loc else None,
             lambda a: self.parent_name(a.parent_id),
             lambda w, a: ("same" if a.parent_id == self.parent_id else "diff") if loc else ""),
            ("Status", "Listed on website" if loc else None, lambda a: a.status,
             lambda w, a: ("same" if a.status == "Active" else "diff") if loc else ""),
            ("Lifetime revenue", None, lambda a: money(a.lifetime_revenue), lambda w, a: ""),
            ("Outstanding AR", None, lambda a: money(a.outstanding_ar), lambda w, a: ""),
            ("Contacts", None, lambda a: "" if self.contacts.get(a.id) is None else str(self.contacts[a.id]),
             lambda w, a: ""),
        ]
        for label, web, getter, judge in specs:
            row = {"field": label, "cells": []}
            if loc:
                row["cells"].append(cell(web or ""))
            for a in accts:
                row["cells"].append(cell(getter(a) or "", judge(web, a)))
            if any(c["value"] for c in row["cells"]):
                rows.append(row)
        return {"columns": columns, "rows": rows}

    def add(self, kind: str, key: str, title: str, *, loc: Location | None, accts: list[Account],
            reasons: list[str], confidence: str, ops: list[dict], preconditions: list[dict],
            sop: dict | None = None) -> str:
        self.out.proposals.append({
            "key": key, "kind": kind, "kind_label": KIND_LABELS[kind], "title": title,
            "confidence": confidence, "reasons": reasons,
            "website": loc.to_dict() if loc else None,
            "accounts": [self.snapshot(a) for a in accts],
            "evidence": self.evidence(loc, accts),
            "sop": sop, "ops": ops, "preconditions": preconditions,
        })
        return key

    @staticmethod
    def describe_match(sig: Signal) -> str:
        if sig.kind == "address":
            how = "identical" if sig.street == "exact" else "equivalent"
            where = "city" if sig.same_city else "ZIP"
            return f"{how} street address and same {where}"
        return f"same city, similar name (similarity {sig.name_sim:.2f}); CRM record has no street to compare"

    # ------------------------------------------------------------ main
    def run(self) -> MatchOutput:
        signals: dict[str, list[Signal]] = {}
        best_for_account: dict[str, tuple[float, str]] = {}
        for loc in self.locations:
            sigs = [score_pair(loc, a) for a in self.pool]
            signals[loc.slug] = sigs
            for s in sigs:
                if s.kind and (s.account.id not in best_for_account or s.score > best_for_account[s.account.id][0]):
                    best_for_account[s.account.id] = (s.score, loc.slug)

        matched_ids: set[str] = set()
        for loc in self.locations:
            group = [s for s in signals[loc.slug] if s.kind and best_for_account[s.account.id][1] == loc.slug]
            matched_ids.update(s.account.id for s in group)
            # Look-alikes we deliberately did NOT link (shown to the reviewer as evidence).
            near = sorted((s for s in signals[loc.slug] if s.veto and (s.same_city or s.same_zip or s.name_sim >= 0.8)),
                          key=lambda s: (not (s.same_city or s.same_zip), -s.name_sim))[:3]
            self._handle_location(loc, group, near)
        self._handle_orphans(matched_ids)
        self._stats()
        return self.out

    def _handle_location(self, loc: Location, group: list[Signal], near: list[Signal]) -> None:
        row = {"slug": loc.slug, "name": loc.name, "city": loc.city, "state": loc.state, "url": loc.url,
               "care": loc.care_offerings, "linked_from": loc.linked_from, "accounts": [], "proposals": [],
               "notes": []}
        self.out.locations.append(row)

        if not (loc.name and loc.city and loc.state):
            row["classification"] = "Website data incomplete"
            row["notes"].append("Scraper could not read name/city/state; check the page manually.")
            return

        if not group:
            self._propose_create(loc, near, row)
            return

        if len(group) > 1:
            for s in group:
                self.contact_count(s.account)
        accts = sorted((s.account for s in group), key=lambda a: survivor_key(a, loc, self.parent_id, self.contacts))
        sig_by_id = {s.account.id: s for s in group}
        surv, losers = accts[0], accts[1:]
        row["accounts"] = [{"id": a.id, "name": a.name,
                            "role": ("matched" if not losers else "survivor") if a is surv else "duplicate"}
                           for a in accts]
        match_reason = f"Matched on {self.describe_match(sig_by_id[surv.id])}."
        confidence = "high" if sig_by_id[surv.id].kind == "address" else "medium"

        needs_parent = surv.parent_id != self.parent_id
        needs_rename = not names_equivalent(surv.name, loc.name)
        needs_activate = surv.status != "Active"
        billing = billing_decision(surv)
        actions: list[str] = []

        if needs_parent and billing.locked:
            actions.append("CHOW (billing SOP)")
            self._propose_chow_split(loc, surv, billing, match_reason, row)
            if losers:
                row["notes"].append("Duplicates of this facility will be proposed after the CHOW is applied "
                                    "(they must point at the new account).")
        else:
            changes: dict = {}
            reasons = [match_reason]
            if needs_rename:
                changes["name"] = loc.name
                reasons.append(f"CRM name '{surv.name}' is outdated; website calls it '{loc.name}'.")
                actions.append("Rename")
            if needs_parent:
                changes["parent_id"] = self.parent_id
                current = (f"Parent is '{self.parent_name(surv.parent_id)}'" if surv.parent_id
                           else "Has no parent account")
                reasons.append(f"{current}, but the community is listed on the Bellhaven website, so it belongs "
                               "under Bellhaven Senior Living.")
                reasons.append(billing.explain())
                actions.append("Re-parent")
            if needs_activate:
                changes["status"] = "Active"
                reasons.append(f"CRM status is '{surv.status}', but the community is listed on the website.")
                actions.append("Reactivate")
            if changes:
                self._propose_fix(loc, surv, changes, reasons, confidence, billing if needs_parent else None, row)
            for loser in losers:
                self._propose_loser(loc, surv, loser, sig_by_id[loser.id], row)
            if losers:
                actions.append(f"{len(losers)} duplicate record(s)")

        if actions:
            row["classification"] = "Needs fix: " + ", ".join(actions)
        else:
            row["classification"] = ("Confident match" if surv.name == loc.name
                                     else "Confident match (cosmetic name variant)")
            row["confidence"] = confidence

    # ------------------------------------------------------------ proposal builders
    def _propose_create(self, loc: Location, near: list[Signal], row: dict) -> None:
        reasons = [f"No CRM account at {loc.street}, {loc.city}, {loc.state} {loc.zip} "
                   f"(checked {len(self.pool)} active facility accounts by address, city/ZIP and name)."]
        for s in near:
            reasons.append(f"Not linked: '{s.account.name}' ({s.account.street or 'no street'}, {s.account.city}, "
                           f"{s.account.state}; parent {self.parent_name(s.account.parent_id)}): {s.veto}.")
        if loc.slug in self.outside_directory:
            reasons.append("Only linked from outside the community directory (e.g. the homepage).")
        note = self.note(f"Created from {loc.url}.")
        key = self.add(
            "create", f"create:{loc.slug}", f"Add missing community: {loc.name} ({loc.city}, {loc.state})",
            loc=loc, accts=[s.account for s in near], reasons=reasons,
            confidence="medium" if near else "high",
            ops=[{"op": "create", "ref": "new", "fields": self.new_account_fields(loc, note)}],
            preconditions=[],
        )
        row["classification"] = "Missing from CRM"
        row["proposals"].append(key)

    def _propose_fix(self, loc, surv, changes, reasons, confidence, billing, row) -> None:
        verbs = []
        if "name" in changes:
            verbs.append("rename")
        if "parent_id" in changes:
            verbs.append("re-parent")
        if "status" in changes:
            verbs.append("reactivate")
        summary_bits = []
        if "name" in changes:
            summary_bits.append(f"renamed from '{surv.name}'")
        if "parent_id" in changes:
            summary_bits.append(f"re-parented from {self.parent_name(surv.parent_id)} to Bellhaven Senior Living")
        if "status" in changes:
            summary_bits.append("reactivated")
        summary = "; ".join(summary_bits)
        note = self.note(summary[:1].upper() + summary[1:] + f" per {loc.url}.")
        pre = [{"account_id": surv.id, "field": "name", "equals": surv.name}] if "name" in changes else []
        if "parent_id" in changes:
            pre += [{"account_id": surv.id, "field": "parent_id", "equals": surv.parent_id},
                    {"account_id": surv.id, "check": "billing_locked", "equals": False}]
        if "status" in changes:
            pre.append({"account_id": surv.id, "field": "status", "equals": surv.status})
        title = f"{' & '.join(verbs).capitalize()}: {surv.name}" + (f" -> {loc.name}" if "name" in changes else "")
        key = self.add(
            "fix", f"fix:{surv.id}:{_fp(changes)}", title, loc=loc, accts=[surv], reasons=reasons,
            confidence=confidence, sop=billing.to_dict() if billing else None,
            ops=[{"op": "update", "account_id": surv.id, "fields": {**changes, "note_append": note}}],
            preconditions=pre,
        )
        row["proposals"].append(key)

    def _propose_chow_split(self, loc, surv, billing, match_reason, row) -> None:
        reasons = [match_reason,
                   f"Parent is '{self.parent_name(surv.parent_id)}'; the website lists it as a Bellhaven community.",
                   billing.explain(),
                   "The old account keeps its billing history and AR, untouched except for chow_current_account."]
        note = self.note(f"New account after change of ownership; predecessor account {surv.id} "
                         f"({self.parent_name(surv.parent_id)}) keeps AR {money(surv.outstanding_ar)}. Source: {loc.url}.")
        key = self.add(
            "chow_split", f"chow:{surv.id}:{self.parent_id}",
            f"Change of ownership: {surv.name} ({self.parent_name(surv.parent_id)} -> Bellhaven)",
            loc=loc, accts=[surv], reasons=reasons, confidence="high", sop=billing.to_dict(),
            ops=[{"op": "create", "ref": "new", "fields": self.new_account_fields(loc, note)},
                 {"op": "update", "account_id": surv.id, "fields": {"chow_current": "$new"}}],
            preconditions=[{"account_id": surv.id, "field": "parent_id", "equals": surv.parent_id},
                           {"account_id": surv.id, "field": "chow_current", "equals": ""},
                           {"account_id": surv.id, "check": "billing_locked", "equals": True}],
        )
        row["proposals"].append(key)

    def _propose_loser(self, loc, surv, loser, sig, row) -> None:
        s_key = survivor_key(surv, loc, self.parent_id, self.contacts)
        l_key = survivor_key(loser, loc, self.parent_id, self.contacts)
        why = f"Kept '{surv.name}' ({surv.id}) as the surviving record because it {_why_survivor(s_key, l_key)}."
        same_place = f"Same facility: {self.describe_match(sig)} ({loser.street} ~ {loc.street})."
        billing = billing_decision(loser)
        if loser.parent_id != self.parent_id and billing.locked:
            key = self.add(
                "chow_link", f"chowlink:{loser.id}:{surv.id}",
                f"CHOW link: {loser.name} -> {surv.name}", loc=loc, accts=[surv, loser],
                reasons=[same_place, why, billing.explain()], confidence="high", sop=billing.to_dict(),
                ops=[{"op": "update", "account_id": loser.id, "fields": {"chow_current": surv.id}}],
                preconditions=[{"account_id": loser.id, "field": "chow_current", "equals": ""},
                               {"account_id": loser.id, "check": "billing_locked", "equals": True},
                               {"account_id": surv.id, "field": "duplicate_of", "equals": ""}],
            )
        else:
            reasons = [same_place, why]
            if loser.parent_id != self.parent_id:
                reasons.append(billing.explain().replace("re-parent directly", "safe to retire as a duplicate"))
            note = self.note(f"Duplicate of {surv.id} ({surv.name}); same address as {loc.url}.")
            key = self.add(
                "duplicate", f"dup:{loser.id}:{surv.id}", f"Duplicate: {loser.name} -> keep {surv.name}",
                loc=loc, accts=[surv, loser], reasons=reasons, confidence="high",
                ops=[{"op": "update", "account_id": loser.id,
                      "fields": {"duplicate_of": surv.id, "status": "Inactive", "note_append": note}}],
                preconditions=[{"account_id": loser.id, "field": "duplicate_of", "equals": ""},
                               {"account_id": surv.id, "field": "duplicate_of", "equals": ""}],
            )
        row["proposals"].append(key)

    def _handle_orphans(self, matched_ids: set[str]) -> None:
        for acct in self.pool:
            if acct.parent_id != self.parent_id or acct.id in matched_ids:
                continue
            entry = {"id": acct.id, "name": acct.name, "city": acct.city, "state": acct.state, "proposals": []}
            self.out.orphans.append(entry)
            if acct.status in ("Needs Review", "Inactive"):
                entry["classification"] = f"Not on website (already {acct.status})"
                continue
            successors = [b for b in self.pool if b.id != acct.id and b.parent_id != self.parent_id
                          and accounts_same_place(acct, b)]
            if successors:
                for b in successors:
                    self.contact_count(b)
                succ = sorted(successors, key=lambda b: (b.status != "Active", not b.parent_id,
                                                        -(self.contacts.get(b.id) or 0), b.id))[0]
                billing = billing_decision(acct)
                sold = (f"'{acct.name}' is no longer on the Bellhaven website, and '{succ.name}' "
                        f"({self.parent_name(succ.parent_id)}) is at the same address ({succ.street}, {succ.city}): "
                        "the facility appears to have been sold.")
                if billing.locked:
                    key = self.add(
                        "chow_link", f"chowlink:{acct.id}:{succ.id}",
                        f"Sold, CHOW link: {acct.name} -> {succ.name}", loc=None, accts=[acct, succ],
                        reasons=[sold, billing.explain(),
                                 "A current account already exists under the new owner, so it is linked "
                                 "instead of creating another one."],
                        confidence="high", sop=billing.to_dict(),
                        ops=[{"op": "update", "account_id": acct.id, "fields": {"chow_current": succ.id}}],
                        preconditions=[{"account_id": acct.id, "field": "chow_current", "equals": ""},
                                       {"account_id": acct.id, "check": "billing_locked", "equals": True}],
                    )
                    entry["classification"] = "Not on website: sold (CHOW link)"
                else:
                    note = self.note(f"Not on Bellhaven website; duplicate of {succ.id} ({succ.name}) at the same address.")
                    key = self.add(
                        "duplicate", f"dup:{acct.id}:{succ.id}", f"Sold, duplicate: {acct.name} -> keep {succ.name}",
                        loc=None, accts=[succ, acct], reasons=[sold, billing.explain().replace(
                            "re-parent directly", "safe to retire as a duplicate of the new owner's record")],
                        confidence="high",
                        ops=[{"op": "update", "account_id": acct.id,
                              "fields": {"duplicate_of": succ.id, "status": "Inactive", "note_append": note}}],
                        preconditions=[{"account_id": acct.id, "field": "duplicate_of", "equals": ""}],
                    )
                    entry["classification"] = "Not on website: sold (duplicate)"
                entry["proposals"].append(key)
                continue
            note = self.note(f"Not listed on the Bellhaven website ({self.site_url or 'operator site'}, "
                             f"{len(self.locations)} communities checked). Verify closure or sale before changing parent.")
            key = self.add(
                "orphan", f"orphan:{acct.id}", f"Not on website: {acct.name} ({acct.city}, {acct.state})",
                loc=None, accts=[acct],
                reasons=[f"Under the Bellhaven parent in the CRM, but none of the {len(self.locations)} communities "
                         "on the website matches it by address or name.",
                         "No other CRM account shares its address, so there is no evidence of a sale.",
                         "Conservative action: set status to Needs Review (parent unchanged) so a rep verifies "
                         "closure vs. sale before anything else changes."],
                confidence="medium",
                ops=[{"op": "update", "account_id": acct.id, "fields": {"status": "Needs Review", "note_append": note}}],
                preconditions=[{"account_id": acct.id, "field": "status", "equals": acct.status},
                               {"account_id": acct.id, "field": "parent_id", "equals": acct.parent_id}],
            )
            entry["classification"] = "Not on website: flag for review"
            entry["proposals"].append(key)

    def _stats(self) -> None:
        by_class: dict[str, int] = {}
        for row in self.out.locations:
            label = row["classification"].split(":")[0]
            by_class[label] = by_class.get(label, 0) + 1
        by_kind: dict[str, int] = {}
        for p in self.out.proposals:
            by_kind[p["kind"]] = by_kind.get(p["kind"], 0) + 1
        self.out.stats = {"locations": len(self.locations), "facility_accounts": len(self.facilities),
                          "by_classification": by_class, "proposals_by_kind": by_kind,
                          "orphans": len(self.out.orphans)}


def find_parent_id(accounts: list[Account], parent_name: str, override: str = "") -> str:
    if override:
        return override
    from .normalize import canonical_name
    target = canonical_name(parent_name)
    referenced = {a.parent_id for a in accounts if a.parent_id}
    candidates = [a for a in accounts if canonical_name(a.name).startswith(target)]
    if not candidates:
        raise ValueError(f"No CRM account named like '{parent_name}'. Set PARENT_ACCOUNT_ID.")
    candidates.sort(key=lambda a: (a.id not in referenced, bool(a.parent_id), bool(a.city), a.id))
    return candidates[0].id
