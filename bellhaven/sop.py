"""Billing SOP for accounts that need a different parent.

  * Revenue history AND outstanding AR > 0  -> do NOT re-parent. Leave the old account
    untouched, create a new account under the correct parent, and set
    chow_current_account on the old account to the new account's id (CHOW).
  * No revenue history, or no outstanding AR -> re-parent the existing account directly.
"""
from __future__ import annotations

from dataclasses import dataclass

from .normalize import money


@dataclass(frozen=True)
class BillingDecision:
    locked: bool
    lifetime_revenue: float
    outstanding_ar: float

    @property
    def action(self) -> str:
        return "chow" if self.locked else "reparent"

    def explain(self) -> str:
        figures = f"Lifetime revenue {money(self.lifetime_revenue)}, outstanding AR {money(self.outstanding_ar)}"
        if self.locked:
            return (f"{figures} -> revenue history AND open AR, so the old account is "
                    "left untouched; a new account is created under the correct parent and linked "
                    "via chow_current_account.")
        return f"{figures} -> no open AR (or no revenue history), so re-parent directly."

    def to_dict(self) -> dict:
        return {"locked": self.locked, "action": self.action, "lifetime_revenue": self.lifetime_revenue,
                "outstanding_ar": self.outstanding_ar, "explanation": self.explain()}


def billing_decision(account) -> BillingDecision:
    rev = float(account.lifetime_revenue or 0)
    ar = float(account.outstanding_ar or 0)
    return BillingDecision(locked=(rev > 0 and ar > 0), lifetime_revenue=rev, outstanding_ar=ar)
