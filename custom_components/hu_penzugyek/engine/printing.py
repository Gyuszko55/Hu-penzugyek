"""Nyomtatható könyvek: pénztárkönyv (egy számla), naplófőkönyv (minden számla) és költséghely-kimutatás adatai."""

from __future__ import annotations

from collections import Counter
from datetime import timedelta
from typing import Any

from ..core.exceptions import ValidationError
from .common import _from_minor, _opt_int

# Ennyi számla, illetve kiadási kategória fér el saját oszlopban; ha több van, a kisebbek az „Egyéb” oszlopba kerülnek.
ACCOUNT_COLUMNS = 5
CATEGORY_COLUMNS = 7
NAMES = 3  # ennyi kategórianév szerepel egy bizonylat megnevezésében

_MOVES = """
    SELECT account_id AS acc, date, CASE kind WHEN 'income' THEN amount ELSE -amount END AS delta FROM transactions
    UNION ALL
    SELECT to_account_id, date, COALESCE(to_amount, amount) FROM transactions WHERE kind = 'transfer'
"""


class Printing:
    """Pénztárkönyv, naplófőkönyv és költséghely-kimutatás."""

    def _print_rate(self, accounts: dict[int, Any]) -> Any:
        """(számla, nap) → az érvényes árfolyam a fő pénznemre; ha csak későbbi van, a legkorábbi (mint a kimutatásokban)."""
        rates: dict[str, list[tuple[str, float]]] = {}
        for r in self._q("SELECT currency, date, rate FROM rates ORDER BY date"):
            rates.setdefault(r["currency"], []).append((r["date"], r["rate"]))

        def rate(acc: int, day: str) -> float | None:
            cur = accounts[acc]["currency"]
            if cur == self._currency:
                return 1.0
            known = rates.get(cur)
            return None if not known else next((v for d, v in reversed(known) if d <= day), known[0][1])

        return rate

    def _balances_before(self, day: str) -> dict[int, int]:
        """Számlánként az egyenleg a megadott nap előtt."""
        moved = {r["acc"]: r["v"] for r in
                 self._q(f"SELECT acc, SUM(delta) AS v FROM ({_MOVES}) WHERE date < ? GROUP BY acc", (day,))}
        return {r["id"]: r["opening_balance"] + moved.get(r["id"], 0)
                for r in self._q("SELECT id, opening_balance FROM accounts")}

    def _print_rows(self, d_from: str, d_to: str, account: int | None = None) -> list[tuple[Any, list[Any]]]:
        """Az időszak bizonylatai időrendben, a tételsoraikkal."""
        where, args = "t.date >= ? AND t.date <= ?", [d_from, d_to]
        if account:
            where += " AND (t.account_id = ? OR t.to_account_id = ?)"
            args += [account, account]
        lines: dict[int, list[Any]] = {}
        for ln in self._q(
            "SELECT l.transaction_id, l.category_id, l.cost_center_id, l.amount, l.note FROM lines l"
            f" JOIN transactions t ON t.id = l.transaction_id WHERE {where} ORDER BY l.id", args):
            lines.setdefault(ln["transaction_id"], []).append(ln)
        rows = self._q(
            "SELECT t.*, p.name AS partner FROM transactions t LEFT JOIN partners p ON p.id = t.partner_id"
            f" WHERE {where} ORDER BY t.date, t.time, t.id", args)
        return [(t, lines.get(t["id"], [])) for t in rows]

    @staticmethod
    def _print_text(t: Any, lines: list[Any], cats: dict[int, str], accounts: dict[int, Any]) -> str:
        if t["kind"] == "transfer":
            text = f"Átvezetés: {accounts[t['account_id']]['name']} → {accounts[t['to_account_id']]['name']}"
        else:
            names = list(dict.fromkeys(cats[ln["category_id"]] for ln in lines if ln["category_id"] in cats))
            text = ", ".join(names[:NAMES]) + (f" és még {len(names) - NAMES}" if len(names) > NAMES else "")
        return " – ".join(x for x in (text, t["note"]) if x)

    def _print_cashbook(self, account_id: Any, date_from: str, date_to: str) -> dict[str, Any]:
        """Egy számla mozgásai időrendben, futó egyenleggel, a számla saját pénznemében."""
        acc = _opt_int(account_id)
        accounts = {r["id"]: r for r in self._q("SELECT * FROM accounts")}
        if acc not in accounts:
            raise ValidationError("A megadott számla nem létezik.")
        start, end = (d.isoformat() for d in self._check_range(date_from, date_to))
        cats = {r["id"]: r["name"] for r in self._q("SELECT id, name FROM categories")}
        balance = opening = self._balances_before(start)[acc]
        income = expense = 0
        rows = []
        for t, lines in self._print_rows(start, end, acc):
            deltas = []
            if t["account_id"] == acc:
                deltas.append(t["amount"] if t["kind"] == "income" else -t["amount"])
            if t["kind"] == "transfer" and t["to_account_id"] == acc:
                deltas.append(t["amount"] if t["to_amount"] is None else t["to_amount"])
            for delta in deltas:
                balance += delta
                income += max(delta, 0)
                expense += max(-delta, 0)
                rows.append({"date": t["date"], "partner": t["partner"] or "",
                             "text": self._print_text(t, lines, cats, accounts),
                             "delta": _from_minor(delta), "balance": _from_minor(balance)})
        return {"account": accounts[acc]["name"], "currency": accounts[acc]["currency"], "date_from": start,
                "date_to": end, "opening": _from_minor(opening), "income": _from_minor(income),
                "expense": _from_minor(expense), "closing": _from_minor(balance), "rows": rows}

    def _print_journal(self, date_from: str, date_to: str) -> dict[str, Any]:
        """Minden bizonylat egy sorban, a fő pénznemben: számlánként Tartozik és Követel, mellette bevétel és kiadás.

        A cells kulcsai: a0T, a0K … (számlák), i (bevétel), c0 … (kiadási főkategóriák). Minden sorban T = K.
        """
        start, end = self._check_range(date_from, date_to)
        before = (start - timedelta(days=1)).isoformat()
        d_from, d_to = start.isoformat(), end.isoformat()
        accounts = {r["id"]: r for r in self._q("SELECT * FROM accounts ORDER BY position, id")}
        info = self._cat_info()
        cats = {r["id"]: r["name"] for r in self._q("SELECT id, name FROM categories")}
        rate = self._print_rate(accounts)

        booked = []
        skipped: set[str] = set()
        moves: Counter = Counter()
        spent: Counter = Counter()
        for t, lines in self._print_rows(d_from, d_to):
            src, dst = t["account_id"], t["to_account_id"]
            if t["kind"] == "transfer":
                got = t["amount"] if t["to_amount"] is None else t["to_amount"]
                r_src, r_dst = rate(src, t["date"]), rate(dst, t["date"])
                if r_dst == 1.0 and accounts[dst]["currency"] == self._currency:
                    value = got
                elif r_src is not None:
                    value = round(t["amount"] * r_src)
                elif r_dst is not None:
                    value = round(got * r_dst)
                else:
                    skipped.add(accounts[src]["currency"])
                    continue
                moves.update([src, dst])
                booked.append((t, lines, value, []))
                continue
            factor = rate(src, t["date"])
            if factor is None:
                skipped.add(accounts[src]["currency"])
                continue
            parts: dict[Any, int] = {}
            rest = t["amount"]
            for ln in lines:
                root = info[ln["category_id"]]["root"] if ln["category_id"] in info else None
                parts[root] = parts.get(root, 0) + ln["amount"]
                rest -= ln["amount"]
            if rest:
                parts[None] = parts.get(None, 0) + rest
            split = [(root, round(v * factor)) for root, v in parts.items()]
            moves[src] += 1
            if t["kind"] == "expense":
                for root, v in split:
                    spent[root] += v
            booked.append((t, lines, sum(v for _, v in split), split))

        opening, closing = self._balances_before(d_from), self._balances_before((end + timedelta(days=1)).isoformat())
        used = [a for a in accounts if moves[a] or opening[a] or closing[a]]
        used.sort(key=lambda a: -moves[a])  # azonos forgalomnál a számlák sorrendje marad
        main = used if len(used) <= ACCOUNT_COLUMNS else used[:ACCOUNT_COLUMNS - 1]
        roots = sorted((k for k in spent if k is not None), key=lambda k: -spent[k])
        fits = len(roots) + (None in spent) <= CATEGORY_COLUMNS
        shown = roots if fits else roots[:CATEGORY_COLUMNS - 1]
        names = [accounts[a]["name"] for a in main] + ([] if len(main) == len(used) else ["Egyéb számlák"])
        columns = [cats[k] for k in shown] + ([] if len(shown) == len(spent) else ["Egyéb"])
        col = {a: min(main.index(a) if a in main else len(main), ACCOUNT_COLUMNS - 1) for a in accounts}

        totals: Counter = Counter()
        rows = []
        for t, lines, value, split in booked:
            cells: Counter = Counter()
            other: list[str] = []
            if t["kind"] == "transfer":
                cells[f"a{col[t['to_account_id']]}T"] += value
                cells[f"a{col[t['account_id']]}K"] += value
            elif t["kind"] == "income":
                cells[f"a{col[t['account_id']]}T"] += value
                cells["i"] += value
            else:
                cells[f"a{col[t['account_id']]}K"] += value
                for root, v in split:
                    cells[f"c{shown.index(root) if root in shown else len(shown)}"] += v
                    if root not in shown:
                        other.append(cats.get(root, "kategória nélkül"))
            totals.update(cells)
            rows.append({"date": t["date"], "partner": t["partner"] or "", "text": self._print_text(t, lines, cats, accounts),
                         "other": other, "cells": {k: _from_minor(v) for k, v in cells.items()}})

        sums = {"opening": [0] * len(names), "closing": [0] * len(names)}
        for a in used:
            for key, balances, day in (("opening", opening, before), ("closing", closing, d_to)):
                factor = rate(a, day)
                if factor is None:
                    if balances[a]:
                        skipped.add(accounts[a]["currency"])
                    continue
                sums[key][col[a]] += round(balances[a] * factor)
        diff = [c - o - totals[f"a{i}T"] + totals[f"a{i}K"]
                for i, (o, c) in enumerate(zip(sums["opening"], sums["closing"], strict=True))]
        debit = sum(v for k, v in totals.items() if k[-1] == "T" or k[0] == "c")
        credit = sum(v for k, v in totals.items() if k[-1] == "K" or k == "i")
        return {
            "currency": self._currency, "date_from": d_from, "date_to": d_to, "accounts": names, "categories": columns,
            "rows": rows, "totals": {k: _from_minor(v) for k, v in totals.items()},
            "opening": [_from_minor(v) for v in sums["opening"]], "closing": [_from_minor(v) for v in sums["closing"]],
            "diff": [_from_minor(v) for v in diff], "debit": _from_minor(debit), "credit": _from_minor(credit),
            "missing_rates": sorted(skipped), "foreign": any(accounts[a]["currency"] != self._currency for a in used),
        }

    def _print_centers(self, date_from: str, date_to: str, cost_center_id: Any = None) -> dict[str, Any]:
        """Bevétel és kiadás költséghelyenként, a fő pénznemben: kategóriánként összesítve és tételesen is.

        cost_center_id: egy költséghely, „none”: a költséghely nélküli tételek, üresen mind. Az átvezetés nem tétel.
        """
        start, end = (d.isoformat() for d in self._check_range(date_from, date_to))
        names = {r["id"]: r["name"] for r in self._q("SELECT id, name FROM cost_centers")}
        every = cost_center_id in (None, "")
        only = None if every or cost_center_id == "none" else _opt_int(cost_center_id)
        if only is None and not every and cost_center_id != "none" or only is not None and only not in names:
            raise ValidationError("A megadott költséghely nem létezik.")
        accounts = {r["id"]: r for r in self._q("SELECT * FROM accounts")}
        info, rate = self._cat_info(), self._print_rate(accounts)
        skipped: set[str] = set()
        foreign = False
        found: dict[Any, list[dict[str, Any]]] = {}
        for t, lines in self._print_rows(start, end):
            if t["kind"] == "transfer":
                continue
            parts = [(ln["cost_center_id"], ln["category_id"], ln["amount"], ln["note"]) for ln in lines]
            if rest := t["amount"] - sum(ln["amount"] for ln in lines):
                parts.append((None, None, rest, ""))
            parts = [p for p in parts if every or p[0] == only]
            factor = rate(t["account_id"], t["date"])
            if parts and factor is None:
                skipped.add(accounts[t["account_id"]]["currency"])
                continue
            foreign = foreign or bool(parts) and accounts[t["account_id"]]["currency"] != self._currency
            for center, cat, value, note in parts:
                found.setdefault(center, []).append({
                    "date": t["date"], "partner": t["partner"] or "", "note": " – ".join(x for x in (t["note"], note) if x),
                    "category": info[cat]["path"] if cat in info else "", "kind": t["kind"], "value": round(value * factor),
                })

        def sums(rows: list[dict[str, Any]]) -> dict[str, float]:
            return {k: _from_minor(sum(r["value"] for r in rows if r["kind"] == k)) for k in ("income", "expense")}

        groups = []
        for center, rows in found.items():
            cats: dict[str, list[dict[str, Any]]] = {}
            for r in rows:
                cats.setdefault(r["category"], []).append(r)
            groups.append({
                "id": center, "name": names.get(center) or "", **sums(rows),
                "categories": sorted(({"name": k, "count": len(v), **sums(v)} for k, v in cats.items()),
                                     key=lambda c: (-c["expense"], -c["income"], c["name"])),
                "rows": [{**{k: r[k] for k in ("date", "partner", "note", "category")},
                          **{k: _from_minor(r["value"]) if r["kind"] == k else 0 for k in ("income", "expense")}} for r in rows],
            })
        groups.sort(key=lambda g: (g["id"] is None, -g["expense"], -g["income"], g["name"]))
        return {
            "currency": self._currency, "date_from": start, "date_to": end, "single": not every,
            "groups": groups,
            **sums([r for rows in found.values() for r in rows]), "missing_rates": sorted(skipped), "foreign": foreign,
        }
