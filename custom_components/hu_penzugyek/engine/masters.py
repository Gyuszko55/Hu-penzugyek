"""Törzsadatok: partnerek, kategóriák, költséghelyek, helyek, beállítások."""

from __future__ import annotations

import json
from typing import Any

from ..core.exceptions import ValidationError
from .common import MASTER_TABLES, PATH_SEP, SETTING_KEYS, _opt_int, _parse_date, _sort_key


class Masters:
    """Törzsadatok: partnerek, kategóriák, költséghelyek, helyek, beállítások."""

    # ------------------------------------------------------------ törzsadatok

    def _cat_info(self) -> dict[int, dict[str, Any]]:
        """Kategóriánként a teljes útvonal, a főkategória és a mélység."""
        rows = {r["id"]: r for r in self._q("SELECT id, name, parent_id FROM categories")}
        info: dict[int, dict[str, Any]] = {}
        for cid in rows:
            chain = [cid]
            while (parent := rows[chain[-1]]["parent_id"]) in rows and parent not in chain:
                chain.append(parent)
            chain.reverse()
            info[cid] = {
                "path": PATH_SEP.join(rows[i]["name"] for i in chain),
                "root": chain[0],
                "root_name": rows[chain[0]]["name"],
                "depth": len(chain) - 1,
                "chain": chain,
            }
        return info

    def _master_list(self, table: str) -> list[dict[str, Any]]:
        if table == "categories":
            info = self._cat_info()
            rows = self._q("SELECT id, name, archived, parent_id FROM categories")
            out = [
                {
                    "id": r["id"],
                    "name": r["name"],
                    "label": info[r["id"]]["path"],
                    "parent_id": r["parent_id"],
                    "depth": info[r["id"]]["depth"],
                    "archived": bool(r["archived"]),
                }
                for r in rows
            ]
            out.sort(key=lambda c: _sort_key(c["label"]))
            return out
        rows = self._q(f"SELECT id, name, archived FROM {table}")
        out = [{"id": r["id"], "name": r["name"], "archived": bool(r["archived"])} for r in rows]
        out.sort(key=lambda r: (r["archived"], _sort_key(r["name"])))
        return out

    def _master_save(
        self,
        table: str,
        name: str,
        id: int | None = None,
        archived: bool = False,
        parent_id: Any = None,
    ) -> dict[str, Any]:
        if table not in MASTER_TABLES:
            raise ValidationError("Ismeretlen törzsadat.")
        name = (name or "").strip()
        if not name:
            raise ValidationError("A név kötelező.")
        if PATH_SEP.strip() in name:
            raise ValidationError(f"A névben nem szerepelhet a(z) {PATH_SEP.strip()} jel.")
        cols, vals = ["name", "archived"], [name, int(bool(archived))]
        if table == "categories":
            parent = _opt_int(parent_id)
            if parent and id:
                info = self._cat_info()
                if parent not in info or int(id) in info[parent]["chain"]:
                    raise ValidationError("A kategória nem lehet saját maga alkategóriája.")
            cols.append("parent_id")
            vals.append(parent)
        if id:
            sets = ", ".join(f"{c}=?" for c in cols)
            self._conn.execute(f"UPDATE {table} SET {sets} WHERE id=?", (*vals, int(id)))
            return {"id": int(id)}
        marks = ",".join("?" * len(cols))
        cur = self._conn.execute(
            f"INSERT INTO {table} ({', '.join(cols)}) VALUES ({marks})", vals
        )
        return {"id": cur.lastrowid}

    def _master_used(self, table: str, id: int) -> bool:
        if table in ("partners", "locations"):
            col = "partner_id" if table == "partners" else "location_id"
            n = self._one(f"SELECT COUNT(*) AS n FROM transactions WHERE {col}=?", (id,))["n"]
            if table == "partners":
                n += self._one("SELECT COUNT(*) AS n FROM schedules WHERE partner_id=?", (id,))["n"]
            return bool(n)
        col = "category_id" if table == "categories" else "cost_center_id"
        if self._one(f"SELECT COUNT(*) AS n FROM lines WHERE {col}=?", (id,))["n"]:
            return True
        if table == "cost_centers" and self._one(
            "SELECT COUNT(*) AS n FROM budget_cost_centers WHERE cost_center_id=?", (id,)
        )["n"]:
            return True
        if table == "categories" and self._one(
            "SELECT COUNT(*) AS n FROM budget_categories WHERE category_id=?", (id,)
        )["n"]:
            return True
        if table == "categories" and self._one(
            "SELECT COUNT(*) AS n FROM categories WHERE parent_id=?", (id,)
        )["n"]:
            return True
        for row in self._q("SELECT lines FROM schedules"):
            if any(ln.get(col) == id for ln in json.loads(row["lines"])):
                return True
        return False

    def _master_delete(self, table: str, id: int) -> dict[str, Any]:
        if table not in MASTER_TABLES:
            raise ValidationError("Ismeretlen törzsadat.")
        id = int(id)
        if self._master_used(table, id):
            self._conn.execute(f"UPDATE {table} SET archived=1 WHERE id=?", (id,))
            return {"archived": True}
        self._conn.execute(f"DELETE FROM {table} WHERE id=?", (id,))
        return {"archived": False}

    def _partner_id(self, partner_id: Any, partner_name: Any) -> int | None:
        """Partner feloldása azonosító vagy név alapján; új nevet létrehoz."""
        pid = _opt_int(partner_id)
        if pid:
            return pid
        name = (partner_name or "").strip()
        if not name:
            return None
        row = self._one("SELECT id FROM partners WHERE name = ? COLLATE NOCASE", (name,))
        if row:
            return row["id"]
        return self._conn.execute("INSERT INTO partners (name) VALUES (?)", (name,)).lastrowid

    def _partner_defaults(self, name: str | None = None) -> dict[str, Any]:
        """A partner legutóbbi bizonylatának kategóriája, költséghelye és helye (kitöltési javaslat)."""
        row = self._one(
            """SELECT t.id, t.kind, t.location_id FROM transactions t
               JOIN partners p ON p.id = t.partner_id
               WHERE p.name = ? COLLATE NOCASE AND t.kind != 'transfer'
               ORDER BY t.date DESC, t.time DESC, t.id DESC LIMIT 1""",
            ((name or "").strip(),),
        )
        if not row:
            return {"found": False}
        line = self._one(
            "SELECT category_id, cost_center_id FROM lines WHERE transaction_id = ?"
            " ORDER BY amount DESC, id LIMIT 1",
            (row["id"],),
        )
        return {
            "found": True,
            "kind": row["kind"],
            "location_id": row["location_id"],
            "category_id": line["category_id"] if line else None,
            "cost_center_id": line["cost_center_id"] if line else None,
        }

    # ------------------------------------------------------------ beállítások

    def _setting_save(self, key: str, value: Any = "") -> dict[str, Any]:
        """Panelbeállítás mentése (pl. melyik Rezsikövető-háztartás számít; üres érték: mind)."""
        if key not in SETTING_KEYS:
            raise ValidationError("Ismeretlen beállítás.")
        value = str(value or "").strip()
        if key == "rezsi_from":
            value = _parse_date(value, "kezdőnap").isoformat()
        if value:
            self._conn.execute(
                "INSERT OR REPLACE INTO settings (key, value) VALUES (?,?)", (key, value)
            )
        else:
            self._conn.execute("DELETE FROM settings WHERE key=?", (key,))
        return {"ok": True}
