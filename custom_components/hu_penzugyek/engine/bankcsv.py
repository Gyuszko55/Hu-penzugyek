"""Banki CSV-kivonat értelmezése: elválasztó, oszlopok, dátum- és összegformátum felismerése.

Tiszta függvények, adatbázis nélkül – a felismerés így önmagában tesztelhető.
"""

from __future__ import annotations

import csv
import hashlib
import io
import re
import unicodedata
from datetime import date
from typing import Any

from ..core import money
from ..core.exceptions import ValidationError

MAX_ROWS = 5000
MAX_BYTES = 2_500_000  # egy websocket-üzenetbe férjen (lásd a dokumentumoknál)
FIELDS = ("date", "amount", "debit", "credit", "fee", "partner", "note", "currency", "state")
FIELD_LABELS = {
    "date": "Dátum", "amount": "Összeg (előjeles)", "debit": "Terhelés (kiadás)", "credit": "Jóváírás (bevétel)",
    "fee": "Díj", "partner": "Partner / megnevezés", "note": "Közlemény", "currency": "Pénznem", "state": "Állapot",
}
# Oszlopfejlécek, amelyekről a mező felismerhető (ékezet nélkül, kisbetűvel); a sorrend az elsőbbség.
_HINTS = {
    # A vásárlás napja (Revolut: Started Date) jobb, mint a banki könyvelésé: ez egyezik a kézi rögzítéssel.
    "date": ("started date", "tranzakcio datuma", "completed date", "konyveles datuma", "konyvelesi datum", "konyveles napja", "teljesites", "ertek nap",
             "erteknap", "booking date", "datum", "date", "idopont"),
    "amount": ("osszeg", "amount", "ertek", "betrag"),
    "debit": ("terheles", "debit", "kiadas", "withdrawal", "paid out"),
    "credit": ("jovairas", "credit", "bevetel", "deposit", "paid in"),
    "fee": ("fee", "dij", "jutalek", "koltseg"),
    "partner": ("partner", "kedvezmenyezett", "ellenoldali nev", "ellenoldal", "merchant", "payee", "megnevezes", "description", "nev", "name"),
    "note": ("kozlemeny", "megjegyzes", "reference", "narrative", "leiras", "note", "memo", "tranzakcio tipusa", "type"),
    "currency": ("penznem", "deviza", "devizanem", "currency"),
    "state": ("state", "statusz", "allapot", "status"),
}
# Nem teljesült tételek állapotai – ezek nem kerülnek be.
_FAILED = ("reverted", "declined", "failed", "pending", "cancelled", "canceled", "elutasit", "visszavon", "sikertelen", "fuggo")
_DATE_YMD = re.compile(r"(\d{4})\s*[-./]\s*(\d{1,2})\s*[-./]\s*(\d{1,2})")
_DATE_XXY = re.compile(r"(\d{1,2})\s*[-./]\s*(\d{1,2})\s*[-./]\s*(\d{4})")
_TIME = re.compile(r"(\d{1,2}):(\d{2})")


def norm(text: Any) -> str:
    """Összehasonlításhoz: ékezet nélkül, kisbetűvel, egyszeres szóközökkel."""
    plain = unicodedata.normalize("NFKD", str(text or "")).encode("ascii", "ignore").decode()
    return re.sub(r"\s+", " ", plain.lower()).strip()


def decode(raw: bytes) -> str:
    # UTF-16 csak akkor, ha a fájl eleje jelzi; különben UTF-8, végül a régi magyar Windows-kódolás.
    order = ("utf-16",) if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else ("utf-8-sig", "cp1250")
    for encoding in order:
        try:
            text = raw.decode(encoding)
        except (UnicodeDecodeError, UnicodeError):
            continue
        if "\x00" not in text:
            return text
    raise ValidationError("A fájl karakterkódolása nem ismerhető fel.")


def split_rows(text: str) -> tuple[str, list[list[str]]]:
    """Az elválasztó felismerése és a sorok cellákra bontása."""
    lines = [ln for ln in text.splitlines() if ln.strip()]
    if not lines:
        raise ValidationError("A fájl üres.")
    sample = lines[:20]
    best, best_score = ";", -1.0
    for delim in (";", ",", "\t", "|"):
        counts = [len(next(csv.reader([ln], delimiter=delim))) for ln in sample]
        common = max(set(counts), key=counts.count)
        score = (common - 1) * counts.count(common) / len(counts)
        if common > 1 and score > best_score:
            best, best_score = delim, score
    rows = [[cell.strip() for cell in row] for row in csv.reader(io.StringIO("\n".join(lines)), delimiter=best)]
    if len(rows) > MAX_ROWS + 1:
        raise ValidationError(f"Túl sok sor (legfeljebb {MAX_ROWS} importálható egyszerre).")
    return best, rows


def parse_amount(text: str) -> int | None:
    """Összeg → egész századrész. Kezeli: „1 234,56", „1,234.56", „-1.234,56 Ft", „(120)", „1234"."""
    raw = (text or "").strip()
    if not raw:
        return None
    negative = raw.startswith("(") and raw.endswith(")")
    cleaned = re.sub(r"[^\d,.\-−+]", "", raw.replace("\u2212", "-"))
    if not re.search(r"\d", cleaned):
        return None
    if cleaned.startswith(("-", "−")) or cleaned.endswith("-"):
        negative = True
    body = cleaned.strip("+-−")
    if "," in body and "." in body:
        decimal = "," if body.rfind(",") > body.rfind(".") else "."
        body = body.replace("." if decimal == "," else ",", "").replace(decimal, ".")
    elif "," in body or "." in body:
        sep = "," if "," in body else "."
        # „1,234" vagy „1.234.567": ezres tagolás; „12,5" vagy „1234,56": tizedes
        if re.fullmatch(rf"\d{{1,3}}(\{sep}\d{{3}})+", body):
            body = body.replace(sep, "")
        elif body.count(sep) == 1:
            body = body.replace(sep, ".")
        else:
            return None
    try:
        value = money.to_minor(body)
    except ValueError:
        return None
    return -value if negative else value


def _date_parts(text: str) -> tuple[str, tuple[int, int, int]] | None:
    match = _DATE_YMD.search(text or "")
    if match:
        return "ymd", (int(match.group(1)), int(match.group(2)), int(match.group(3)))
    match = _DATE_XXY.search(text or "")
    if match:
        return "xxy", (int(match.group(1)), int(match.group(2)), int(match.group(3)))
    return None


def parse_date(text: str, month_first: bool = False) -> tuple[str, str] | None:
    """Dátum (és ha van, időpont) → („ÉÉÉÉ-HH-NN", „ÓÓ:PP")."""
    parts = _date_parts(text)
    if not parts:
        return None
    kind, (a, b, c) = parts
    year, month, day = (a, b, c) if kind == "ymd" else ((c, a, b) if month_first else (c, b, a))
    try:
        day_text = date(year, month, day).isoformat()
    except ValueError:
        return None
    time_match = _TIME.search(_DATE_YMD.sub("", _DATE_XXY.sub("", text)))
    time_text = ""
    if time_match and int(time_match.group(1)) < 24 and int(time_match.group(2)) < 60:
        time_text = f"{int(time_match.group(1)):02d}:{time_match.group(2)}"
    return day_text, time_text


def _looks_like_data(row: list[str]) -> bool:
    return any(_date_parts(cell) for cell in row)


def detect(rows: list[list[str]]) -> tuple[list[str], list[list[str]], dict[str, int | None]]:
    """Fejléc és oszlopok felismerése. Visszaadja: oszlopnevek, adatsorok, mező → oszlopindex."""
    width = max(len(r) for r in rows)
    rows = [r + [""] * (width - len(r)) for r in rows]
    # A kivonatok elején gyakran van néhány tájékoztató sor: a fejléc az első adatsor előtti utolsó sor.
    first_data = next((i for i, r in enumerate(rows) if _looks_like_data(r)), None)
    if first_data is None:
        raise ValidationError("A fájlban nem találtam dátumot tartalmazó sort.")
    if first_data > 0 and sum(1 for c in rows[first_data - 1] if c) >= 2:
        columns = [c or f"{i + 1}. oszlop" for i, c in enumerate(rows[first_data - 1])]
    else:
        columns = [f"{i + 1}. oszlop" for i in range(width)]
    data = rows[first_data:]
    names = [norm(c) for c in columns]
    mapping: dict[str, int | None] = dict.fromkeys(FIELDS)
    used: set[int] = set()
    for field in FIELDS:
        for hint in _HINTS[field]:
            hit = next((i for i, n in enumerate(names) if i not in used and (n == hint or hint in n)), None)
            if hit is not None:
                mapping[field] = hit
                used.add(hit)
                break
    sample = data[:50]
    if mapping["date"] is None:
        mapping["date"] = next((i for i in range(width) if sum(1 for r in sample if _date_parts(r[i])) >= len(sample) * 0.8), None)
    if mapping["amount"] is None and mapping["debit"] is None and mapping["credit"] is None:
        # Fejléc nélkül: az az oszlop az összeg, ahol szinte minden cella szám, és van benne negatív vagy tizedes érték.
        for i in range(width):
            if i in used or i == mapping["date"]:
                continue
            cells = [r[i] for r in sample if r[i]]
            if cells and all(parse_amount(c) is not None and not _date_parts(c) for c in cells) and any(re.search(r"[-−,.(]", c) for c in cells):
                mapping["amount"] = i
                break
    if mapping["partner"] is None:
        # A leghosszabb szöveges oszlop a megnevezés.
        best, best_len = None, 0.0
        for i in range(width):
            if i in (mapping["date"], mapping["amount"], mapping["debit"], mapping["credit"], mapping["note"], mapping["currency"], mapping["state"], mapping["fee"]):
                continue
            cells = [r[i] for r in sample if r[i] and parse_amount(r[i]) is None and not _date_parts(r[i])]
            average = sum(len(c) for c in cells) / len(sample) if sample else 0
            if average > best_len:
                best, best_len = i, average
        mapping["partner"] = best
    return columns, data, mapping


def read_rows(data: list[list[str]], mapping: dict[str, Any]) -> list[dict[str, Any]]:
    """Az adatsorok értelmezése a megadott oszlop-hozzárendeléssel."""
    def col(field: str) -> int | None:
        value = mapping.get(field)
        return int(value) if value not in (None, "", -1) else None

    idx = {field: col(field) for field in FIELDS}
    if idx["date"] is None:
        raise ValidationError("Add meg, melyik oszlop a dátum.")
    if idx["amount"] is None and idx["debit"] is None and idx["credit"] is None:
        raise ValidationError("Add meg, melyik oszlop az összeg (vagy a terhelés és a jóváírás).")
    cell = lambda row, field: (row[idx[field]] if idx[field] is not None and idx[field] < len(row) else "").strip()  # noqa: E731
    # Nap/hónap sorrend: ha valahol az első szám 12-nél nagyobb, az a nap; ha a második, akkor hónap van elöl.
    firsts = [p[1] for p in (_date_parts(cell(r, "date")) for r in data) if p and p[0] == "xxy"]
    month_first = any(b > 12 for _, b, _ in firsts) and not any(a > 12 for a, _, _ in firsts)
    out, seen = [], {}
    for number, row in enumerate(data):
        item: dict[str, Any] = {"index": number, "error": None, "partner": cell(row, "partner"), "note": cell(row, "note"),
                                "currency": cell(row, "currency").upper(), "raw": " · ".join(c for c in row if c)[:200]}
        parsed = parse_date(cell(row, "date"), month_first)
        item["date"], item["time"] = parsed if parsed else (None, "")
        if idx["amount"] is not None:
            minor = parse_amount(cell(row, "amount"))
        else:
            debit, credit = parse_amount(cell(row, "debit")), parse_amount(cell(row, "credit"))
            minor = None if debit is None and credit is None else abs(credit or 0) - abs(debit or 0)
        fee = parse_amount(cell(row, "fee")) if idx["fee"] is not None else None
        if minor is not None and fee:
            minor -= abs(fee)  # a díj a számlát terheli
        item["minor"] = minor
        state = norm(cell(row, "state"))
        if state and any(word in state for word in _FAILED):
            item["error"] = f"nem teljesült ({cell(row, 'state')})"
        elif not parsed:
            item["error"] = "nem értelmezhető dátum"
        elif minor is None:
            item["error"] = "nem értelmezhető összeg"
        elif minor == 0:
            item["error"] = "nulla összeg"
        if item["error"] is None:
            item["kind"] = "income" if minor > 0 else "expense"
            key = f"{item['date']}|{minor}|{norm(item['partner'])}|{norm(item['note'])}"
            seen[key] = seen.get(key, 0) + 1
            # Két teljesen egyforma sor (pl. két kávé ugyanaznap) két külön tétel: a sorszám is része az ujjlenyomatnak.
            item["hash"] = hashlib.sha1(f"{key}|{seen[key]}".encode()).hexdigest()
        out.append(item)
    return out
