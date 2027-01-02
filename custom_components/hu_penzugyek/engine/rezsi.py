"""A Rezsikövető számlái: párosítás a saját ütemezésekkel, fizetendők, könyvelési állapot.

A pillanatképet a Home Assistant felőli réteg adja át (`rezsi_source.py`), a memóriában marad: a Rezsikövető
adatai nem kerülnek az adatbázisba. A könyvelési állapot (lekönyvelt, nem könyvelendő) viszont igen.
"""

from __future__ import annotations

import json
import re
import unicodedata
from datetime import date, timedelta
from typing import Any

from ..core.exceptions import ValidationError
from .common import _from_minor, _to_minor

HORIZON_DAYS = 30
CURRENCY = "HUF"  # a Rezsikövető forintban számol
# A közmű fajtája is azonosít: az „MVM Áram” ütemezés a villanyfiókra szól.
WORDS = {
    "villany": ("aram", "villany", "villamos"),
    "gaz": ("gaz", "foldgaz"),
    "viz": ("viz", "csatorna", "vizdij"),
    "tavho": ("tavho", "tavfutes"),
    "hulladek": ("hulladek", "szemet", "szemetdij"),
    "kozos": ("kozoskoltseg",),
}
EXACT, PARTIAL, WORD = 3, 2, 1
# Ennyi napon belüli, hasonló összegű bizonylat lehet ugyanaz a fizetés (kézzel vagy importálva rögzítve).
SAME_DAYS = 7
SAME_RATIO = 0.03


def _norm(text: Any) -> str:
    base = unicodedata.normalize("NFKD", str(text or "")).casefold()
    return re.sub(r"[^a-z0-9]", "", base)


def _same(a: str, b: str) -> int:
    if not a or not b:
        return 0
    if a == b:
        return EXACT
    return PARTIAL if min(len(a), len(b)) >= 4 and (a in b or b in a) else 0


def _strength(texts: list[Any], target: dict[str, Any]) -> int:
    """Mennyire biztos, hogy a szövegek (név, partner) a Rezsikövető-fiókra vagy -tételre szólnak; 0 = nem."""
    mine = [_norm(t) for t in texts]
    best = max((_same(m, n) for m in mine for n in target["names"]), default=0)
    if best or not target["words"]:
        return best
    tokens = {_norm(w) for t in texts for w in re.split(r"[\W_]+", str(t or ""))}
    return WORD if tokens & set(target["words"]) else 0


class Rezsi:
    """A Rezsikövetőből átvett számlák és a könyvelési állapotuk."""

    _ext: dict[str, Any] | None = None  # a legutóbbi pillanatkép
    _ext_error: str = ""

    # ------------------------------------------------------- pillanatkép

    def _ext_chosen(self) -> str:
        row = self._one("SELECT value FROM settings WHERE key='rezsi_home'")
        return row["value"] if row else ""

    def _ext_homes(self) -> list[dict[str, Any]]:
        """A beszámító háztartások: a kiválasztott; „Mind” vagy már nem létező választás esetén az összes."""
        homes = (self._ext or {}).get("homes") or []
        chosen = self._ext_chosen()
        return [h for h in homes if h["entry_id"] == chosen] or homes

    def _ext_sync(self, snapshot: dict[str, Any] | None = None) -> dict[str, Any]:
        """Új pillanatkép átvétele, és a saját ütemezések párosítása. Pillanatkép nélkül a meglévővel párosít újra.

        Ha a Rezsikövető épp nem olvasható (pl. a Home Assistant indul), a korábbi állapot marad érvényben.
        """
        fresh = False  # más lett-e a Rezsikövető adata az előzőhöz képest
        if snapshot is not None:
            status = snapshot.get("status")
            chosen, missing = self._ext_chosen(), snapshot.get("missing") or []
            if status == "absent":
                self._ext, self._ext_error = None, ""
                return self._ext_cover([])
            if status != "ok":
                self._ext_error = snapshot.get("error") or "nem érhető el"
                return {"changed": 0}
            known = {h["entry_id"] for h in snapshot["homes"]}
            if missing and (chosen in missing or chosen not in known):
                self._ext_error = "a háztartás még nincs betöltve"
                return {"changed": 0}
            fresh = snapshot != self._ext
            self._ext, self._ext_error = snapshot, ""
            # A kifizetett számlák közül csak az innentől fizetetteket kínáljuk könyvelésre: a korábbiak már megvannak.
            self._conn.execute(
                "INSERT OR IGNORE INTO settings (key, value) VALUES ('rezsi_from', ?)", (self._today().replace(day=1).isoformat(),)
            )
        if self._ext is None:
            return {"changed": 0}
        targets = self._ext_targets()
        covered = []
        for s in self._ext_schedules():
            best = max(targets, key=lambda t: self._ext_rank(s, t), default=None)
            if best and _strength([s["name"], s["partner_name"]], best):
                covered.append({"id": s["id"], "name": best["label"]})
        changed = self._ext_cover(covered)["changed"] + int(fresh)
        # Csak friss pillanatképpel: a régiben még nem látszik, amit azóta elküldtünk.
        return {"changed": changed + (self._ext_reconcile() if snapshot is not None else 0)}

    def _ext_cover(self, items: list[dict[str, Any]]) -> dict[str, Any]:
        """Mely saját ütemezéseket kezeli a Rezsikövető.

        A Rezsikövető adatainak van elsőbbsége: az így megjelölt ütemezés nem számít az esedékes
        tételek, az előrejelzés, a költségkeretek és az értesítés közé, amíg a jelölés él.
        """
        want = {int(i["id"]): str(i.get("name") or "")[:120] for i in items}
        changed = 0
        for r in self._q("SELECT id, ext_covered, ext_name FROM schedules"):
            covered, name = int(r["id"] in want), want.get(r["id"], "")
            if covered != r["ext_covered"] or name != r["ext_name"]:
                self._conn.execute("UPDATE schedules SET ext_covered=?, ext_name=? WHERE id=?", (covered, name, r["id"]))
                changed += 1
        return {"changed": changed}

    # -------------------------------------------------------- párosítás

    def _ext_schedules(self) -> list[dict[str, Any]]:
        return [dict(r) for r in self._q(
            "SELECT s.*, p.name AS partner_name, a.currency AS currency FROM schedules s"
            " JOIN accounts a ON a.id = s.account_id LEFT JOIN partners p ON p.id = s.partner_id WHERE s.kind = 'expense' ORDER BY s.id"
        )]

    def _ext_targets(self) -> list[dict[str, Any]]:
        """Amire egy ütemezés szólhat: fiókonként egy, előfizetéses fióknál tételenként egy."""
        out = []
        for home in self._ext_homes():
            for acc in home["accounts"]:
                key = f"{home['entry_id']}:{acc['sid']}"
                if acc["itemized"]:
                    for item in acc["items"]:
                        out.append({"key": f"{key}:{item['key']}", "label": item["name"] or acc["name"], "words": (),
                                    "names": [_norm(item["name"]), _norm(item["provider"])], "amount": item["amount"]})
                else:
                    amounts = [b["amount"] for b in acc["bills"] if b["amount"] > 0]
                    out.append({"key": key, "label": acc["name"], "words": WORDS.get(acc["utility"], ()),
                                "names": [_norm(acc["name"]), _norm(acc["provider"])], "amount": amounts[-1] if amounts else 0})
        return out

    @staticmethod
    def _ext_rank(schedule: dict[str, Any], target: dict[str, Any]) -> tuple[int, int, float]:
        """A legjobb pár: a tétel saját neve, aztán a bármilyen (szolgáltató, közmű) egyezés, végül a közelebbi összeg."""
        total = _strength([schedule["name"], schedule["partner_name"]], target)
        return (_same(_norm(schedule["name"]), _norm(target["label"])) if total else -1, total,
                -abs(_from_minor(schedule["amount"]) - target["amount"]))

    def _ext_defaults(self) -> dict[str, dict[str, Any]]:
        """Fiókonként / tételenként a könyvelés alapértékei: a megjegyzett besorolás, ennek híján a párosított ütemezésé."""
        schedules, targets, out = self._ext_schedules(), self._ext_targets(), {}
        active = [s for s in schedules if s["active"]] or schedules
        for target in targets:
            best = max(active, key=lambda s: self._ext_rank(s, target), default=None)
            found: dict[str, Any] = {"account_id": None, "category_id": None, "cost_center_id": None, "forced": False}
            if best and self._ext_rank(best, target)[1]:
                own = max(targets, key=lambda t: self._ext_rank(best, t))  # amire az ütemezés valójában szól
                line = (json.loads(best["lines"]) or [{}])[0]
                found = {
                    # Más pénznemű számlát nem ajánlunk fel: a Rezsikövető összege forint.
                    "account_id": best["account_id"] if best["currency"] == CURRENCY else None,
                    "category_id": line.get("category_id"), "cost_center_id": line.get("cost_center_id"),
                    # Azonos szolgáltató másik tételére nem hat; a közmű fajtájára szóló ütemezés (pl. „Áram”) minden ilyen fiókra igen.
                    "forced": bool(best["ext_force"]) and (own["key"] == target["key"] or bool(own["words"]) and own["words"] == target["words"]),
                }
            out[target["key"]] = {**target, **found}
        for r in self._q("SELECT * FROM ext_links"):
            if r["key"] in out:
                out[r["key"]].update({k: r[k] for k in ("account_id", "category_id", "cost_center_id")})
        return out

    # ------------------------------------------------------- fizetendők

    def _ext_rows(self, until: date) -> list[dict[str, Any]]:
        """A Rezsikövető tételei, amelyekhez itt még nincs bizonylat.

        open: megérkezett, kifizetetlen; paid: kifizetett (akár magától, beszedéssel), de itt még nincs lekönyvelve;
        expected: várható, a számla még nem érkezett meg. forced: a saját ütemezés számít helyette.
        """
        if self._ext is None:
            return []
        limit = until.isoformat()
        row = self._one("SELECT value FROM settings WHERE key='rezsi_from'")
        since = row["value"] if row else self._today().replace(day=1).isoformat()
        done = {r["key"] for r in self._q("SELECT key FROM ext_booked UNION SELECT key FROM ext_skipped")}
        defaults = self._ext_defaults()
        out = []
        for home in self._ext_homes():
            for acc in home["accounts"]:
                group = "elofizetes" if acc["utility"] == "elofizetes" else "rezsi" if acc["category"] == "rezsi" else "egyeb"
                items = {i["key"]: i for i in acc["items"]}
                by_name = {i["name"]: i for i in acc["items"]}

                def entry(item: dict[str, Any] | None, **extra: Any) -> dict[str, Any]:
                    link = f"{home['entry_id']}:{acc['sid']}" + (f":{item['key']}" if item else "")
                    known = defaults.get(link) or {}
                    return {
                        "entry_id": home["entry_id"], "home": home["name"], "sid": acc["sid"], "account": acc["name"], "group": group,
                        "link_key": link, "name": (item or {}).get("name") or acc["name"],
                        "partner": (item or {}).get("provider") or acc["provider"] or acc["name"],
                        "forced": bool(known.get("forced")), "maybe": None, "unbilled": False, "basis": "",
                        **{k: known.get(k) for k in ("account_id", "category_id", "cost_center_id")}, **extra,
                    }

                for bill in acc["bills"]:
                    key = f"{home['entry_id']}:{acc['sid']}:{bill['number']}"
                    if bill["amount"] <= 0 or key in done:
                        continue
                    # Az előfizetéses fiók tételeiből előállított számla sorszáma: T-<tétel>-ÉÉÉÉ-HH
                    match = re.fullmatch(r"T-(.+)-\d{4}-\d{2}", bill["number"])
                    item = items.get(match.group(1)) if match else None
                    if bill["state"] == "nyitott" and bill["due"] <= limit:
                        out.append(entry(item, state="open", due=bill["due"], key=key, number=bill["number"], amount=bill["amount"]))
                    elif bill["state"] == "kifizetve" and bill["paid_on"] >= since:
                        paid = entry(item, state="paid", due=bill["paid_on"], key=key, number=bill["number"], amount=bill["amount"])
                        if bill.get("expected"):  # előre kifizetve, a számla még nem érkezett meg
                            paid |= {"unbilled": True, "number": "", "name": bill.get("name") or paid["name"]}
                        out.append(paid)
                for v in acc["expected"]:
                    key = f"{home['entry_id']}:{acc['sid']}:{v['id']}" if v.get("id") else None
                    if v["amount"] > 0 and v["due"] <= limit and key not in done:
                        row_out = entry(by_name.get(v["name"]), state="expected", due=v["due"], key=key, number="", amount=v["amount"],
                                        unbilled=True, basis=v.get("basis") or "")
                        out.append({**row_out, "name": v["name"] or row_out["name"]})
        self._ext_maybe(out, defaults)
        out.sort(key=lambda i: (i["due"], _norm(i["name"])))
        return out

    def _ext_maybe(self, rows: list[dict[str, Any]], defaults: dict[str, dict[str, Any]]) -> None:
        """Meglévő bizonylat, amely valószínűleg ugyanez a fizetés – hogy ne kerüljön be kétszer. Dönteni a felhasználó dönt."""
        bills = [r for r in rows if r["key"] and r["state"] != "expected"]
        if not bills:
            return
        first = date.fromisoformat(min(r["due"] for r in bills)) - timedelta(days=SAME_DAYS)
        candidates = [dict(t) for t in self._q(
            "SELECT t.id, t.date, t.amount, t.note, p.name AS partner_name FROM transactions t"
            " JOIN accounts a ON a.id = t.account_id LEFT JOIN partners p ON p.id = t.partner_id"
            " WHERE t.kind = 'expense' AND a.currency = ? AND t.date >= ? AND t.id NOT IN (SELECT tx_id FROM ext_booked)",
            (CURRENCY, first.isoformat()),
        )]
        used: set[int] = set()
        for r in sorted(bills, key=lambda x: x["due"]):
            target, amount, day = defaults.get(r["link_key"]), _to_minor(r["amount"]), date.fromisoformat(r["due"])
            best = None
            for t in candidates:
                days, diff = abs((date.fromisoformat(t["date"]) - day).days), abs(t["amount"] - amount)
                if t["id"] in used or days > SAME_DAYS or diff > amount * SAME_RATIO or not target:
                    continue
                if _strength([t["partner_name"], t["note"]], target) and (best is None or (diff, days) < best[0]):
                    best = ((diff, days), t)
            if best:
                used.add(best[1]["id"])
                r["maybe"] = {"tx_id": best[1]["id"], "date": best[1]["date"], "amount": _from_minor(best[1]["amount"])}

    def _ext_items(self) -> dict[str, Any]:
        """A panel Rezsikövető-kártyáihoz és a cash-flow-hoz: minden ismert tétel, és a választható háztartások.

        later: a 30 napon túl fizetendők (a Rezsikövető a várható számlákat kb. két hónapra előre számolja).
        """
        homes, chosen = (self._ext or {}).get("homes") or [], self._ext_chosen()
        row = self._one("SELECT value FROM settings WHERE key='rezsi_from'")
        limit = (self._today() + timedelta(days=HORIZON_DAYS)).isoformat()
        return {
            "present": self._ext is not None or bool(self._ext_error),
            "error": self._ext_error if self._ext is None else "",
            "items": [{**r, "later": r["state"] != "paid" and r["due"] > limit} for r in self._ext_rows(date.max)],
            "homes": len(self._ext_homes()),
            "all_homes": [{"entry_id": h["entry_id"], "name": h["name"]} for h in homes],
            "chosen": chosen,
            "missing": bool(chosen) and bool(homes) and chosen not in {h["entry_id"] for h in homes},
            "since": row["value"] if row else "",
            "auto": (self._one("SELECT value FROM settings WHERE key='rezsi_auto'") or {"value": "1"})["value"] != "0",
            "notices": self._ext_notices(),
            "skipped": self._one("SELECT COUNT(*) FROM ext_skipped")[0],
        }

    def _ext_due(self) -> list[dict[str, Any]]:
        """Teendők: a lejárt és ma esedékes számlák, valamint a kifizetett, de itt még le nem könyveltek."""
        today = self._today()
        return [{k: r[k] for k in ("name", "partner", "amount", "due", "state")} | {"currency": CURRENCY}
                for r in self._ext_rows(today) if r["state"] in ("open", "paid") and not r["forced"]]

    def _ext_planned(self, first: date, last: date) -> list[tuple[int | None, int | None, float]]:
        """A hónapban még könyvelésre váró kiadások kategóriánként, a költségkeretek várható összegéhez (század egységben)."""
        rate = 1.0 if self._currency == CURRENCY else self._latest_rates().get(CURRENCY)
        if rate is None:
            return []
        return [(r["category_id"], r["cost_center_id"], _to_minor(r["amount"]) * rate) for r in self._ext_rows(last)
                if not r["forced"] and not r["maybe"] and (r["state"] != "paid" or first.isoformat() <= r["due"] <= last.isoformat())]

    # -------------------------------------------------- könyvelési állapot

    def _ext_state(self) -> dict[str, Any]:
        """Mely külső (Rezsikövető-) számlák vannak már lekönyvelve, és fiókonként a megjegyzett besorolás."""
        return {
            "booked": {r["key"]: r["tx_id"] for r in self._q("SELECT key, tx_id FROM ext_booked")},
            "links": {
                r["key"]: {
                    "account_id": r["account_id"],
                    "category_id": r["category_id"],
                    "cost_center_id": r["cost_center_id"],
                }
                for r in self._q("SELECT * FROM ext_links")
            },
        }

    def _ext_book(self, key: str, tx_id: int, link_key: str | None = None, mark: bool = True) -> dict[str, Any]:
        """Egy külső számla összekötése a belőle készült (vagy már meglévő) bizonylattal.

        A fiókhoz (link_key) megjegyezzük a bizonylat számláját, kategóriáját és költséghelyét,
        hogy a következő alkalommal már előre ki legyen töltve. mark: a Rezsikövető is kapja meg, hogy kifizetted, és mikor.
        """
        key = (key or "").strip()
        if not key:
            raise ValidationError("Hiányzik a külső számla azonosítója.")
        row = self._one("SELECT account_id, date FROM transactions WHERE id=?", (int(tx_id),))
        if not row:
            raise ValidationError("A bizonylat nem található.")
        self._conn.execute(
            "INSERT OR REPLACE INTO ext_booked (key, tx_id) VALUES (?,?)", (key, int(tx_id))
        )
        bill = self._ext_bills().get(key)
        unbilled = bool(bill and bill.get("expected"))
        day = bill["day"] if bill else None
        # Küldés nélkül a két oldal mostani állapota a kiindulás; küldésnél a bizonylat napja még „új”.
        self._ext_agree(key, tx_on=row["date"] if not mark or day == row["date"] else None, ext_on=day, withdrawn=0, prepaid=int(unbilled))
        if link_key:
            line = self._one(
                "SELECT category_id, cost_center_id FROM lines WHERE transaction_id=? ORDER BY id LIMIT 1",
                (int(tx_id),),
            )
            self._conn.execute(
                "INSERT OR REPLACE INTO ext_links (key, account_id, category_id, cost_center_id)"
                " VALUES (?,?,?,?)",
                (
                    link_key,
                    row["account_id"],
                    line["category_id"] if line else None,
                    line["cost_center_id"] if line else None,
                ),
            )
        return {"ok": True}

    def _ext_skip(self, key: str) -> dict[str, Any]:
        """Kifizetett számla, amelyhez itt nem kell bizonylat (pl. más fizette)."""
        key = (key or "").strip()
        if not key:
            raise ValidationError("Hiányzik a külső számla azonosítója.")
        self._conn.execute("INSERT OR IGNORE INTO ext_skipped (key) VALUES (?)", (key,))
        return {"ok": True}

    def _ext_skip_clear(self) -> dict[str, Any]:
        """A „nem kell könyvelni” jelölések törlése: a számlák újra megjelennek."""
        return {"restored": self._conn.execute("DELETE FROM ext_skipped").rowcount}
