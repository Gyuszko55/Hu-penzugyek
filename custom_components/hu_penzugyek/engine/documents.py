"""Dokumentumok (számla, blokk fotója, PDF) csatolása bizonylathoz."""

from __future__ import annotations

import base64
import hashlib
import os
import re
from typing import Any

from ..core.exceptions import ValidationError

DOCS_DIR = "hu_penzugyek_docs"
# A fájl base64-ben, egyetlen websocket-üzenetben érkezik; a Home Assistant 4 MiB-nál nagyobb üzenetnél
# bontja a kapcsolatot, a base64 pedig harmadával növeli a méretet – ezért 2,5 MB a felső határ.
MAX_BYTES = 2_500_000
MAX_PER_TX = 10
# A fájl típusát a tartalma elejéről állapítjuk meg, nem a nevéből vagy a küldött típusból.
_KINDS: tuple[tuple[str, str, Any], ...] = (
    ("image/jpeg", "jpg", lambda b: b[:3] == b"\xff\xd8\xff"),
    ("image/png", "png", lambda b: b[:8] == b"\x89PNG\r\n\x1a\n"),
    ("image/gif", "gif", lambda b: b[:6] in (b"GIF87a", b"GIF89a")),
    ("image/webp", "webp", lambda b: b[:4] == b"RIFF" and b[8:12] == b"WEBP"),
    ("image/heic", "heic", lambda b: b[4:8] == b"ftyp" and b[8:12] in (b"heic", b"heix", b"heif", b"mif1", b"msf1")),
    ("application/pdf", "pdf", lambda b: b[:5] == b"%PDF-"),
)


def sniff(data: bytes) -> tuple[str, str] | None:
    for mime, ext, test in _KINDS:
        if test(data):
            return mime, ext
    return None


class Documents:
    """A fájlok a `config/hu_penzugyek_docs` mappában vannak; az adatbázis a nevüket, méretüket és ujjlenyomatukat őrzi."""

    def _docs_dir(self) -> str:
        return os.path.join(os.path.dirname(os.path.abspath(self._path)), DOCS_DIR)

    def _doc_path(self, stored: str) -> str:
        if not re.fullmatch(r"[0-9a-f]{16}_\d+\.[a-z0-9]{2,5}", stored or ""):
            raise ValidationError("Érvénytelen dokumentumnév.")
        return os.path.join(self._docs_dir(), stored)

    def _doc_row(self, r: Any) -> dict[str, Any]:
        return {
            "id": r["id"], "tx_id": r["tx_id"], "name": r["name"], "mime": r["mime"], "size": r["size"], "created": r["created"],
            "image": r["mime"].startswith("image/"), "missing": not os.path.isfile(os.path.join(self._docs_dir(), r["stored"])),
        }

    def _doc_list(self, tx_id: int) -> list[dict[str, Any]]:
        return [self._doc_row(r) for r in self._q("SELECT * FROM documents WHERE tx_id=? ORDER BY id", (int(tx_id),))]

    def _doc_add(self, tx_id: int, name: str, data_b64: str) -> dict[str, Any]:
        if not self._one("SELECT 1 FROM transactions WHERE id=?", (int(tx_id),)):
            raise ValidationError("A bizonylat nem található.")
        if self._one("SELECT COUNT(*) FROM documents WHERE tx_id=?", (int(tx_id),))[0] >= MAX_PER_TX:
            raise ValidationError(f"Egy bizonylathoz legfeljebb {MAX_PER_TX} dokumentum csatolható.")
        try:
            data = base64.b64decode(data_b64 or "", validate=True)
        except (ValueError, TypeError) as err:
            raise ValidationError("A fájl nem olvasható.") from err
        if not data:
            raise ValidationError("A fájl üres.")
        if len(data) > MAX_BYTES:
            raise ValidationError("A fájl túl nagy (legfeljebb 2,5 MB).")
        kind = sniff(data)
        if not kind:
            raise ValidationError("Csak kép (JPEG, PNG, GIF, WebP, HEIC) vagy PDF csatolható.")
        mime, ext = kind
        digest = hashlib.sha256(data).hexdigest()
        if self._one("SELECT 1 FROM documents WHERE tx_id=? AND sha256=?", (int(tx_id), digest)):
            raise ValidationError("Ez a fájl már csatolva van ehhez a bizonylathoz.")
        # A megjelenített név: az eredetiből csak a fájlnév, veszélyes karakterek nélkül.
        shown = re.sub(r"[\x00-\x1f\\/:*?\"<>|]+", "_", os.path.basename(str(name or "").replace("\\", "/"))).strip()[:120] or f"dokumentum.{ext}"
        doc_id = self._conn.execute(
            "INSERT INTO documents (tx_id, orig_tx_id, name, stored, mime, size, sha256, created) VALUES (?,?,?,?,?,?,?,?)",
            (int(tx_id), int(tx_id), shown, "", mime, len(data), digest, self._clock.stamp()),
        ).lastrowid
        stored = f"{digest[:16]}_{doc_id}.{ext}"
        os.makedirs(self._docs_dir(), exist_ok=True)
        path = self._doc_path(stored)
        # Ha a művelet bármi miatt visszagördül (akár a véglegesítéskor), a fájl sem maradhat meg.
        self._on_rollback.append(lambda: os.path.exists(path) and os.remove(path))
        with open(path, "wb") as handle:
            handle.write(data)
        self._conn.execute("UPDATE documents SET stored=? WHERE id=?", (stored, doc_id))
        return {"id": doc_id, "name": shown, "mime": mime, "size": len(data)}

    def _doc_get(self, id: int) -> dict[str, Any]:
        r = self._one("SELECT * FROM documents WHERE id=?", (int(id),))
        if not r:
            raise ValidationError("A dokumentum nem található.")
        path = self._doc_path(r["stored"])
        if not os.path.isfile(path):
            raise ValidationError("A dokumentum fájlja hiányzik a tárolóból.")
        with open(path, "rb") as handle:
            data = handle.read()
        if hashlib.sha256(data).hexdigest() != r["sha256"]:
            raise ValidationError("A dokumentum fájlja megsérült vagy megváltozott.")
        return {"id": r["id"], "name": r["name"], "mime": r["mime"], "size": r["size"], "data_b64": base64.b64encode(data).decode()}

    def _doc_delete(self, id: int) -> dict[str, Any]:
        r = self._one("SELECT * FROM documents WHERE id=?", (int(id),))
        if not r:
            raise ValidationError("A dokumentum nem található.")
        self._conn.execute("DELETE FROM documents WHERE id=?", (int(id),))
        path = self._doc_path(r["stored"]) if r["stored"] else None
        if path:
            # A fájl csak a sikeres véglegesítés után törlődik: visszagördülésnél a rekord és a fájl is megmarad.
            self._on_commit.append(lambda: os.path.isfile(path) and os.remove(path))
        return {"ok": True, "name": r["name"]}

    def _doc_orphans(self) -> dict[str, Any]:
        """Törölt bizonylatok megmaradt dokumentumai (a bizonylat visszahozásakor újra hozzá kapcsolódnak)."""
        rows = self._q("SELECT * FROM documents WHERE tx_id IS NULL ORDER BY id")
        return {"count": len(rows), "size": sum(r["size"] for r in rows), "items": [self._doc_row(r) for r in rows],
                "stray": len(self._doc_stray_files())}

    def _doc_purge_orphans(self) -> dict[str, Any]:
        """A törölt bizonylatok dokumentumainak végleges törlése."""
        rows = self._q("SELECT id FROM documents WHERE tx_id IS NULL")
        for r in rows:
            self._doc_delete(r["id"])
        stray = self._doc_stray_files()
        for name in stray:
            self._on_commit.append(lambda p=os.path.join(self._docs_dir(), name): os.path.isfile(p) and os.remove(p))
        return {"deleted": len(rows), "stray": len(stray), "name": f"{len(rows)} dokumentum"}

    def _doc_stray_files(self) -> list[str]:
        """A tárolómappa saját elnevezésű fájljai, amelyekhez nincs rekord (pl. régebbi mentés visszaállítása után)."""
        folder = self._docs_dir()
        if not os.path.isdir(folder):
            return []
        known = {r["stored"] for r in self._q("SELECT stored FROM documents")}
        return sorted(n for n in os.listdir(folder) if n not in known and re.fullmatch(r"[0-9a-f]{16}_\d+\.[a-z0-9]{2,5}", n))
