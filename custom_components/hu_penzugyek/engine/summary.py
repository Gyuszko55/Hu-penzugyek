"""Áttekintő összesítés és az induló adatcsomag."""

from __future__ import annotations

import calendar
from typing import Any

from .common import _from_minor


class Summary:
    """Áttekintő összesítés és az induló adatcsomag."""

    # ------------------------------------------------------------ összesítés

    def _summary(self) -> dict[str, Any]:
        today = self._today()
        month_from = today.replace(day=1).isoformat()
        month_to = today.replace(day=calendar.monthrange(today.year, today.month)[1]).isoformat()
        sums = {
            r["kind"]: r["total"]
            for r in self._q(
                "SELECT t.kind, SUM(t.amount) AS total FROM transactions t"
                " JOIN accounts a ON a.id = t.account_id"
                " WHERE t.date >= ? AND t.date <= ? AND a.currency = ? GROUP BY t.kind",
                (month_from, month_to, self._currency),
            )
        }
        accounts = [a for a in self._accounts() if not a["archived"]]
        totals: dict[str, float] = {}
        for acc in accounts:
            totals[acc["currency"]] = round(totals.get(acc["currency"], 0) + acc["balance"], 2)
        due = [
            {
                "id": s["id"],
                "name": s["name"],
                "kind": s["kind"],
                "amount": s["amount"],
                "currency": s["currency"],
                "next_due": occ["due"],
                "occurrence": occ["date"],
                "moved": occ["moved"],
                "account_id": s["account_id"],
                "account_name": s["account_name"],
                "partner_name": s["partner_name"],
            }
            for s in self._schedule_list(active_only=True, counted_only=True)
            for occ in s["pending"]
            if occ["due"] <= today.isoformat()
        ]
        due.sort(key=lambda item: item["next_due"])
        ext_due = self._ext_due()
        latest = self._latest_rates()
        missing = self._missing_rates()
        total_all = None
        if not any(cur != self._currency and cur not in latest for cur in totals):
            total_all = round(
                sum(v * (1 if cur == self._currency else latest[cur]) for cur, v in totals.items()), 2
            )
        return {
            "today": today.isoformat(),
            "currency": self._currency,
            "accounts": accounts,
            # Minden létező számla (az archivált is): a már nem létezők szenzorai törölhetők.
            "account_ids": [r["id"] for r in self._q("SELECT id FROM accounts")],
            "total": totals.get(self._currency, 0),
            "totals": totals,
            "total_all": total_all,
            "missing_rates": missing,
            "budgets": [b for b in self._budget_list() if not b["archived"]],
            "month_expense": _from_minor(sums.get("expense")),
            "month_income": _from_minor(sums.get("income")),
            "due": due,
            # A Rezsikövető teendői: lejárt / ma esedékes számla, és a kifizetett, de még le nem könyvelt.
            "ext_due": ext_due,
            "due_count": len(due) + len(ext_due),
            # Nettó vagyon: számlák + eszközök − kötelezettségek (None, ha hiányzik hozzá árfolyam).
            "net_worth": self._summary_net_worth(today),
        }

    def _summary_net_worth(self, today) -> float | None:
        now = self._net_worth_on(today, {})
        return None if now["missing_rates"] else now["net"]

    def _bootstrap(self) -> dict[str, Any]:
        return {
            "currency": self._currency,
            "accounts": self._accounts(),
            "partners": self._master_list("partners"),
            "cost_centers": self._master_list("cost_centers"),
            "categories": self._master_list("categories"),
            "locations": self._master_list("locations"),
            "rates": self._rate_list(),
            "settings": {r["key"]: r["value"] for r in self._q("SELECT key, value FROM settings")},
            # Az utoljára rögzített bizonylat számlája: új bizonylatnál ez az alapérték.
            "last_account_id": (
                self._one(
                    "SELECT t.account_id AS id FROM transactions t JOIN accounts a ON a.id = t.account_id"
                    " WHERE a.archived = 0 ORDER BY t.id DESC LIMIT 1"
                )
                or {"id": None}
            )["id"],
            "summary": self._summary(),
        }
