"""Kimutatások: csoportosítás, havi bontás, eredménykimutatás, tételes lista."""

from __future__ import annotations

from datetime import date
from typing import Any

from ..core.exceptions import ValidationError
from .common import (
    _CONVERT,
    _GROUPS,
    _REPORT_FROM,
    _add_months,
    _from_minor,
    _opt_int,
    _parse_date,
    _prev_range,
)


class Reports:
    """Kimutatások: csoportosítás, havi bontás, eredménykimutatás, tételes lista."""

    # ----------------------------------------------------------- kimutatások

    def _resolver(self, group: str):
        """Nyers SQL kulcs → (megjelenített kulcs, név)."""
        if group == "month":
            return lambda k: (k, k)
        if group in ("category", "category_top"):
            info = self._cat_info()
            if group == "category":
                return lambda k: (k, info[k]["path"] if k in info else None)
            return lambda k: (
                (info[k]["root"], info[k]["root_name"]) if k in info else (None, None)
            )
        table = {
            "partner": "partners",
            "cost_center": "cost_centers",
            "location": "locations",
            "account": "accounts",
        }[group]
        names = {r["id"]: r["name"] for r in self._q(f"SELECT id, name FROM {table}")}
        return lambda k: (k, names.get(k))

    def _report_sums(
        self,
        groups: list[str],
        kind: str,
        d_from: date,
        d_to: date,
        account_ids: Any,
        currency: str | None,
    ) -> dict[tuple, int]:
        """Tételsorok összege a megadott csoportosítások szerint.

        A visszaadott szótár kulcsa a csoportonkénti (kulcs, név) párok sora.
        """
        if kind not in ("expense", "income"):
            raise ValidationError("A kimutatás kiadásra vagy bevételre kérhető.")
        cur = (currency or self._currency).upper()
        where = "WHERE t.kind = ? AND t.date >= ? AND t.date <= ?"
        args: list[Any] = [kind, d_from.isoformat(), d_to.isoformat()]
        amount = "l.amount"
        if cur == "ALL":
            # Minden pénznem a fő pénznemre váltva, a tétel napján érvényes
            # (annál nem későbbi) árfolyamon; ha csak későbbi van, a legkorábbin.
            amount = (
                "l.amount * CASE WHEN a.currency = ? THEN 1.0 ELSE COALESCE("
                "(SELECT r.rate FROM rates r WHERE r.currency = a.currency AND r.date <= t.date"
                " ORDER BY r.date DESC LIMIT 1),"
                "(SELECT r.rate FROM rates r WHERE r.currency = a.currency"
                " ORDER BY r.date LIMIT 1)) END"
            )
            args.insert(0, self._currency)
        else:
            where += " AND a.currency = ?"
            args.append(cur)
        ids = [int(i) for i in (account_ids or []) if _opt_int(i)]
        if ids:
            where += f" AND t.account_id IN ({','.join('?' * len(ids))})"
            args += ids
        cols = ", ".join(f"{_GROUPS[g]} AS k{i}" for i, g in enumerate(groups))
        keys = ", ".join(f"k{i}" for i in range(len(groups)))
        resolvers = [self._resolver(g) for g in groups]
        out: dict[tuple, int] = {}
        for r in self._q(
            f"SELECT {cols}, SUM({amount}) AS total {_REPORT_FROM} {where} GROUP BY {keys}", args
        ):
            if r["total"] is None:  # nincs árfolyam ehhez a pénznemhez
                continue
            key = tuple(res(r[f"k{i}"]) for i, res in enumerate(resolvers))
            out[key] = out.get(key, 0) + round(r["total"])
        return out

    def _report_currency(self, currency: str | None) -> dict[str, Any]:
        cur = (currency or self._currency).upper()
        if cur == "ALL":
            return {"currency": self._currency, "converted": True,
                    "missing_rates": self._missing_rates(), "estimated_rates": self._estimated_rates()}
        return {"currency": cur, "converted": False, "missing_rates": [], "estimated_rates": []}

    @staticmethod
    def _check_range(date_from: str, date_to: str) -> tuple[date, date]:
        d_from, d_to = _parse_date(date_from), _parse_date(date_to)
        if d_to < d_from:
            raise ValidationError("A záró dátum nem lehet korábbi a kezdő dátumnál.")
        return d_from, d_to

    def _report(
        self,
        group_by: str,
        date_from: str,
        date_to: str,
        kind: str = "expense",
        then_by: str | None = None,
        account_ids: list[int] | None = None,
        currency: str | None = None,
    ) -> dict[str, Any]:
        if group_by not in _GROUPS or (then_by and then_by not in _GROUPS):
            raise ValidationError("Ismeretlen csoportosítás.")
        if then_by == group_by:
            then_by = None
        d_from, d_to = self._check_range(date_from, date_to)
        p_from, p_to = _prev_range(d_from, d_to)
        current = self._report_sums([group_by], kind, d_from, d_to, account_ids, currency)
        previous = self._report_sums([group_by], kind, p_from, p_to, account_ids, currency)

        children: dict[Any, list[dict[str, Any]]] = {}
        if then_by:
            detail = self._report_sums([group_by, then_by], kind, d_from, d_to, account_ids, currency)
            for (first, second), total in detail.items():
                children.setdefault(first, []).append(
                    {"id": second[0], "name": second[1], "total": _from_minor(total)}
                )
            for items in children.values():
                items.sort(key=lambda c: -c["total"])

        rows = [
            {
                "id": key[0],
                "name": key[1],
                "total": _from_minor(total),
                "prev": _from_minor(previous.get((key,), 0)),
                "children": children.get(key, []),
            }
            for (key,), total in current.items()
        ]
        if group_by == "month":
            rows.sort(key=lambda r: r["id"])
        else:
            rows.sort(key=lambda r: -r["total"])
        return {
            "date_from": d_from.isoformat(),
            "date_to": d_to.isoformat(),
            "prev_from": p_from.isoformat(),
            "prev_to": p_to.isoformat(),
            **self._report_currency(currency),
            "rows": rows,
            "total": _from_minor(sum(current.values())),
            "prev_total": _from_minor(sum(previous.values())),
        }

    def _report_monthly(
        self,
        group_by: str,
        date_from: str,
        date_to: str,
        kind: str = "expense",
        account_ids: list[int] | None = None,
        currency: str | None = None,
    ) -> dict[str, Any]:
        if group_by not in _GROUPS or group_by == "month":
            raise ValidationError("Ismeretlen csoportosítás.")
        d_from, d_to = self._check_range(date_from, date_to)
        months: list[str] = []
        cur = date(d_from.year, d_from.month, 1)
        while cur <= d_to and len(months) < 120:
            months.append(cur.strftime("%Y-%m"))
            cur = _add_months(cur, 1, 1)
        index = {m: i for i, m in enumerate(months)}
        groups: dict[Any, dict[str, Any]] = {}
        sums = self._report_sums([group_by, "month"], kind, d_from, d_to, account_ids, currency)
        for (key, month), total in sums.items():
            grp = groups.setdefault(
                key, {"id": key[0], "name": key[1], "values": [0.0] * len(months)}
            )
            if month[0] in index:
                grp["values"][index[month[0]]] = _from_minor(total)
        rows = list(groups.values())
        for row in rows:
            row["total"] = round(sum(row["values"]), 2)
        rows.sort(key=lambda r: -r["total"])
        return {
            "months": months,
            **self._report_currency(currency),
            "rows": rows,
            "totals": [round(sum(r["values"][i] for r in rows), 2) for i in range(len(months))],
        }

    # ------------------------------------------------ jelentés és lefúrás

    def _amount_sql(self, currency: str | None) -> tuple[str, list[Any], str, list[Any]]:
        """(összeg-kifejezés, elé kerülő paraméterek, WHERE-kiegészítés, paraméterei)."""
        cur = (currency or self._currency).upper()
        if cur == "ALL":
            return _CONVERT, [self._currency], "", []
        return "l.amount", [], " AND a.currency = ?", [cur]

    @staticmethod
    def _account_filter(account_ids: Any) -> tuple[str, list[int]]:
        ids = [int(i) for i in (account_ids or []) if _opt_int(i)]
        if not ids:
            return "", []
        return f" AND t.account_id IN ({','.join('?' * len(ids))})", ids

    def _cat_descendants(self, ids: list[int]) -> list[int]:
        """A megadott kategóriák és minden alkategóriájuk."""
        wanted = set(ids)
        return [cid for cid, item in self._cat_info().items() if wanted & set(item["chain"])]

    def _statement(
        self,
        date_from: str,
        date_to: str,
        account_ids: list[int] | None = None,
        currency: str | None = None,
    ) -> dict[str, Any]:
        """Bevételek és kiadások egy nézetben, kategóriafával és cash flow adatokkal."""
        d_from, d_to = self._check_range(date_from, date_to)
        p_from, p_to = _prev_range(d_from, d_to)
        amount, pre, cur_where, cur_args = self._amount_sql(currency)
        acc_where, acc_args = self._account_filter(account_ids)
        where = (
            "WHERE t.kind IN ('expense', 'income') AND t.date >= ? AND t.date <= ?"
            f"{cur_where}{acc_where}"
        )

        def load(start: date, end: date) -> tuple[dict[str, dict[Any, int]], dict[str, int]]:
            args = [*pre, start.isoformat(), end.isoformat(), *cur_args, *acc_args]
            sums: dict[str, dict[Any, int]] = {"expense": {}, "income": {}}
            for r in self._q(
                f"SELECT t.kind AS kind, l.category_id AS cat, SUM({amount}) AS total"
                f" {_REPORT_FROM} {where} GROUP BY t.kind, l.category_id",
                args,
            ):
                if r["total"] is not None:
                    sums[r["kind"]][r["cat"]] = round(r["total"])
            counts = {"expense": 0, "income": 0}
            for r in self._q(
                f"SELECT t.kind AS kind, COUNT(DISTINCT t.id) AS n {_REPORT_FROM} {where}"
                " GROUP BY t.kind",
                args[len(pre):],
            ):
                counts[r["kind"]] = r["n"]
            return sums, counts

        current, counts = load(d_from, d_to)
        previous, _ = load(p_from, p_to)

        rows = {r["id"]: r for r in self._q("SELECT id, name, parent_id FROM categories")}
        kids: dict[Any, list[int]] = {}
        for cid, row in rows.items():
            parent = row["parent_id"] if row["parent_id"] in rows else None
            kids.setdefault(parent, []).append(cid)

        def tree(cur: dict[Any, int], prev: dict[Any, int]) -> list[dict[str, Any]]:
            def node(cid: int) -> dict[str, Any] | None:
                children = [n for n in (node(k) for k in kids.get(cid, [])) if n]
                own, own_prev = cur.get(cid, 0), prev.get(cid, 0)
                total = own + sum(c["total"] for c in children)
                total_prev = own_prev + sum(c["prev"] for c in children)
                if not children and not own and not own_prev:
                    return None
                if children and (own or own_prev):
                    # A közvetlenül a szülőre könyvelt összeg külön sorban.
                    children.append(
                        {"id": cid, "name": rows[cid]["name"], "total": own, "prev": own_prev,
                         "own": True, "children": []}
                    )
                children.sort(key=lambda c: -abs(c["total"]))
                return {"id": cid, "name": rows[cid]["name"], "total": total, "prev": total_prev,
                        "own": not children, "children": children}

            out = [n for n in (node(k) for k in kids.get(None, [])) if n]
            if cur.get(None) or prev.get(None):
                out.append({"id": None, "name": None, "total": cur.get(None, 0),
                            "prev": prev.get(None, 0), "own": True, "children": []})
            out.sort(key=lambda c: -abs(c["total"]))
            return out

        def to_float(nodes: list[dict[str, Any]]) -> list[dict[str, Any]]:
            return [
                {**n, "total": _from_minor(n["total"]), "prev": _from_minor(n["prev"]),
                 "children": to_float(n["children"])}
                for n in nodes
            ]

        def side(kind: str) -> dict[str, Any]:
            return {
                "total": _from_minor(sum(current[kind].values())),
                "prev": _from_minor(sum(previous[kind].values())),
                "count": counts[kind],
                "tree": to_float(tree(current[kind], previous[kind])),
            }

        income, expense = side("income"), side("expense")
        today = self._today()
        last = min(d_to, today) if d_from <= today else d_to
        return {
            "date_from": d_from.isoformat(),
            "date_to": d_to.isoformat(),
            "prev_from": p_from.isoformat(),
            "prev_to": p_to.isoformat(),
            **self._report_currency(currency),
            "days": max((last - d_from).days + 1, 1),
            "income": income,
            "expense": expense,
            "net": round(income["total"] - expense["total"], 2),
            "prev_net": round(income["prev"] - expense["prev"], 2),
        }

    def _entries(
        self,
        date_from: str,
        date_to: str,
        kind: str = "expense",
        filters: list[dict[str, Any]] | None = None,
        account_ids: list[int] | None = None,
        currency: str | None = None,
        limit: int = 300,
    ) -> dict[str, Any]:
        """Egy kimutatás-sor mögötti tételsorok (lefúrás)."""
        if kind not in ("expense", "income"):
            raise ValidationError("A lefúrás kiadásra vagy bevételre kérhető.")
        d_from, d_to = self._check_range(date_from, date_to)
        where = "WHERE t.kind = ? AND t.date >= ? AND t.date <= ?"
        args: list[Any] = [kind, d_from.isoformat(), d_to.isoformat()]
        cur = (currency or self._currency).upper()
        if cur != "ALL":
            where += " AND a.currency = ?"
            args.append(cur)
        acc_where, acc_args = self._account_filter(account_ids)
        where += acc_where
        args += acc_args
        for flt in filters or []:
            group, key = flt.get("group"), flt.get("key")
            if group in ("category_tree", "category_top"):
                if key is None:
                    where += " AND l.category_id IS NULL"
                else:
                    ids = self._cat_descendants([int(key)]) or [-1]
                    where += f" AND l.category_id IN ({','.join('?' * len(ids))})"
                    args += ids
            elif group in _GROUPS:
                if key is None:
                    where += f" AND {_GROUPS[group]} IS NULL"
                else:
                    where += f" AND {_GROUPS[group]} = ?"
                    args.append(key)
            else:
                raise ValidationError("Ismeretlen szűrő.")
        limit = min(max(int(limit), 1), 1000)
        rows = self._q(
            f"""
            SELECT t.id AS tx_id, t.date, t.time, t.note AS tx_note, l.note, l.amount,
                   l.category_id, a.name AS account_name, a.currency, p.name AS partner_name,
                   cc.name AS cost_center_name, lo.name AS location_name
            {_REPORT_FROM}
            LEFT JOIN partners p ON p.id = t.partner_id
            LEFT JOIN cost_centers cc ON cc.id = l.cost_center_id
            LEFT JOIN locations lo ON lo.id = t.location_id
            {where}
            ORDER BY t.date DESC, t.time DESC, t.id DESC, l.id LIMIT ?
            """,
            [*args, limit + 1],
        )
        cats = self._cat_info()
        return {
            "kind": kind,
            "truncated": len(rows) > limit,
            "items": [
                {
                    "tx_id": r["tx_id"],
                    "date": r["date"],
                    "time": r["time"],
                    "location_name": r["location_name"],
                    "partner_name": r["partner_name"],
                    "account_name": r["account_name"],
                    "currency": r["currency"],
                    "amount": _from_minor(r["amount"]),
                    "note": r["note"] or r["tx_note"],
                    "category_name": cats[r["category_id"]]["path"] if r["category_id"] in cats else None,
                    "cost_center_name": r["cost_center_name"],
                }
                for r in rows[:limit]
            ],
        }
