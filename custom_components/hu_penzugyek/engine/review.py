"""Havi körkép: egy hónap bevétele és kiadása, és miben tért el a szokásostól."""

from __future__ import annotations

from datetime import date, timedelta
from statistics import median
from typing import Any

from ..core.exceptions import ValidationError
from .common import _add_months, _from_minor

CHART_MONTHS = 6  # ennyi hónap látszik az oszlopokon
USUAL_MONTHS = 12  # legfeljebb ennyi korábbi hónapból számoljuk a szokásos összeget
USUAL_MIN = 2  # ennyi korábbi hónap kell hozzá
CHANGES = 7
COLORS = 8
# A hónap első napjaiban még az előző hónap a beszédes, ezért az nyílik meg.
EARLY_DAYS = 10
# A gyakori főkategóriák mindig ugyanazt a színt kapják; a többi a szabadon maradó színekből, a legnagyobbtól lefelé.
FIXED = {"élelmiszer": 1, "közlekedés": 2, "lakás": 3, "szabadidő": 4, "hobbi": 5, "egészség": 6, "étkezés": 7, "előfizetések": 8}


def _month(day: date) -> str:
    return day.strftime("%Y-%m")


class Review:
    """A Kimutatások első lapjának adatai."""

    def _review_colors(self, totals: dict[Any, int], names: dict[Any, str | None]) -> dict[Any, int]:
        """Főkategóriánként a szín sorszáma (1–8); 0: szürke. Hónapról hónapra ugyanaz."""
        out: dict[Any, int] = {}
        for key in totals:
            slot = FIXED.get((names[key] or "").strip().casefold())
            if slot and slot not in out.values():
                out[key] = slot
        free = [n for n in range(1, COLORS + 1) if n not in out.values()]
        rest = sorted((k for k in totals if k is not None and k not in out), key=lambda k: -totals[k])
        out.update(zip(rest, free, strict=False))
        return {k: out.get(k, 0) for k in totals}

    def _month_review(self, month: str | None = None, currency: str | None = None) -> dict[str, Any]:
        """Egy hónap körképe. Hónap nélkül a mostani, a hónap elején az előző."""
        today = self._today()
        last = today.replace(day=1)
        row = self._one("SELECT MIN(date) AS first FROM transactions WHERE kind IN ('income', 'expense')")
        first = min(date.fromisoformat(row["first"]).replace(day=1), last) if row and row["first"] else last
        if month:
            try:
                chosen = date.fromisoformat(f"{month}-01")
            except (TypeError, ValueError):
                raise ValidationError("Érvénytelen hónap.") from None
            chosen = min(max(chosen, first), last)
        else:
            chosen = last if today.day > EARLY_DAYS else max(_add_months(last, -1, 1), first)

        end = _add_months(last, 1, 1) - timedelta(days=1)
        income = self._report_sums(["month"], "income", first, end, None, currency)
        expense = self._report_sums(["category_top", "month"], "expense", first, end, None, currency)
        names: dict[Any, str | None] = {}
        per: dict[Any, dict[str, int]] = {}  # főkategória → hónap → összeg
        for ((key, name), (mon, _)), total in expense.items():
            names[key] = name
            per.setdefault(key, {})[mon] = total
        colors = self._review_colors({k: sum(v.values()) for k, v in per.items()}, names)
        inc = {mon: total for ((mon, _),), total in income.items()}
        exp: dict[str, int] = {}
        for values in per.values():
            for mon, total in values.items():
                exp[mon] = exp.get(mon, 0) + total

        # Az oszlopok a legutóbbi hónapokat mutatják; régebbi hónapnál a választott az utolsó (a legelső hónapoknál is hat oszlop).
        to = last if chosen > _add_months(last, -CHART_MONTHS, 1) else min(max(chosen, _add_months(first, CHART_MONTHS - 1, 1)), last)
        months = [m for i in range(CHART_MONTHS - 1, -1, -1) if (m := _add_months(to, -i, 1)) >= first]

        cur = _month(chosen)
        chosen_end = _add_months(chosen, 1, 1) - timedelta(days=1)
        children: dict[Any, list[dict[str, Any]]] = {}
        for ((top, _), (key, name)), total in self._report_sums(["category_top", "category"], "expense", chosen, chosen_end, None, currency).items():
            children.setdefault(top, []).append({"id": key, "name": (name or "").split(" › ")[-1] or None, "total": _from_minor(total)})
        sources = [
            {"id": key, "name": (name or "").split(" › ")[-1] or None, "total": _from_minor(total)}
            for ((key, name),), total in self._report_sums(["category"], "income", chosen, chosen_end, None, currency).items()
        ]
        before = [_month(m) for i in range(USUAL_MONTHS, 0, -1) if (m := _add_months(chosen, -i, 1)) >= first]
        changes = []
        if len(before) >= USUAL_MIN:
            for key, values in per.items():
                now, usual = values.get(cur, 0), round(median(values.get(m, 0) for m in before))
                if now != usual:
                    changes.append({"id": key, "name": names[key], "color": colors[key], "total": _from_minor(now),
                                    "usual": _from_minor(usual), "diff": _from_minor(now - usual)})
            changes.sort(key=lambda c: -abs(c["diff"]))
        total_in, total_out = inc.get(cur, 0), exp.get(cur, 0)
        return {
            "month": cur,
            "first": _month(first),
            "last": _month(last),
            "date_from": chosen.isoformat(),
            "date_to": chosen_end.isoformat(),
            "partial": chosen == last,
            **self._report_currency(currency),
            "income": _from_minor(total_in),
            "expense": _from_minor(total_out),
            "balance": _from_minor(total_in - total_out),
            "months": [{"month": _month(m), "income": _from_minor(inc.get(_month(m), 0)), "expense": _from_minor(exp.get(_month(m), 0))} for m in months],
            "sources": sorted(sources, key=lambda r: -r["total"]),
            "rows": sorted(
                ({"id": k, "name": names[k], "color": colors[k], "total": _from_minor(v[cur]),
                  "children": sorted(children.get(k, []), key=lambda c: -c["total"])} for k, v in per.items() if v.get(cur)),
                key=lambda r: -r["total"],
            ),
            "usual_months": len(before),
            "usual_min": USUAL_MIN,
            "changes": changes[:CHANGES],
        }
