"""Az integráció saját kódjának (`__init__.py`) futtatása Home Assistant nélkül, helyettesítő modulokkal.

Ez nem pótolja a valódi Home Assistantban végzett próbát: a helyettesítők nem ellenőrzik, hogy a
Home Assistant felületeit jól használjuk-e. Azt viszont igen, hogy a beállítás, a websocket-parancs,
a szolgáltatás, a napi feladat és a leállítás kódja hiba nélkül lefut, és azt teszi, amit várunk.
"""

import asyncio
import importlib
import sys
import types
from datetime import datetime

import pytest

from loader import COMPONENT

ROOT = "hp_integration"


class _Anything:
    """Bármilyen attribútumra és hívásra válaszoló helyettesítő."""

    def __init__(self, *a, **k):
        pass

    def __call__(self, *a, **k):
        return _Anything()

    def __getattr__(self, name):
        return _Anything()


class _Module(types.ModuleType):
    def __getattr__(self, name):
        if name.startswith("__"):
            raise AttributeError(name)
        value = _Anything if name[:1].isupper() else _Anything()
        setattr(self, name, value)
        return value


class FakeCoordinator:
    def __init__(self, hass, logger, *, config_entry=None, name=None, update_method=None, update_interval=None):
        self.update_method, self.data, self.refreshes = update_method, None, 0

    async def async_config_entry_first_refresh(self):
        await self.async_refresh()

    async def async_refresh(self):
        self.data = await self.update_method()
        self.refreshes += 1


class FakeHass:
    def __init__(self, folder):
        self.rezsi_entries = []
        self.data, self.fired, self.tasks, self.services_registered, self.notifications = {}, [], [], {}, []
        self.config = types.SimpleNamespace(path=lambda name: str(folder / name), currency="HUF")
        self.http = types.SimpleNamespace(async_register_static_paths=self._noop)
        self.config_entries = types.SimpleNamespace(async_forward_entry_setups=self._noop, async_unload_platforms=self._true, async_reload=self._noop,
                                                    async_entries=lambda domain: self.rezsi_entries)
        self.bus = types.SimpleNamespace(async_fire=lambda kind, data=None: self.fired.append((kind, data)))
        self.services = types.SimpleNamespace(
            async_register=lambda domain, name, handler, **k: self.services_registered.__setitem__((domain, name), handler),
            async_remove=lambda domain, name: self.services_registered.pop((domain, name), None),
            has_service=lambda domain, name: False,
            async_call=self._noop,
        )

    async def _noop(self, *a, **k):
        return None

    async def _true(self, *a, **k):
        return True

    async def async_add_executor_job(self, func, *args):
        return func(*args)

    def async_create_task(self, coro):
        self.tasks.append(asyncio.ensure_future(coro))

    async def settle(self):
        while self.tasks:
            await self.tasks.pop(0)


class FakeEntry:
    def __init__(self, options=None):
        self.data, self.options, self.entry_id, self.unloads = {}, options or {}, "e1", []

    def async_on_unload(self, func):
        self.unloads.append(func)

    def add_update_listener(self, func):
        return lambda: None


class FakeConnection:
    def __init__(self, admin=True):
        self.user = types.SimpleNamespace(is_admin=admin)
        self.results, self.errors = {}, {}

    def send_result(self, ident, result):
        self.results[ident] = result

    def send_error(self, ident, code, message):
        self.errors[ident] = (code, message)


@pytest.fixture
def integration(monkeypatch):
    """Az integráció modulja helyettesítő Home Assistant-modulokkal betöltve."""
    daily, hourly, started = {}, {}, {}
    for name in ("voluptuous", "homeassistant", "homeassistant.components", "homeassistant.components.http", "homeassistant.config_entries",
                 "homeassistant.const", "homeassistant.core", "homeassistant.exceptions", "homeassistant.helpers", "homeassistant.helpers.config_validation",
                 "homeassistant.helpers.dispatcher", "homeassistant.helpers.event", "homeassistant.helpers.start", "homeassistant.helpers.entity_registry", "homeassistant.helpers.update_coordinator", "homeassistant.util",
                 "homeassistant.util.dt"):
        if name == "voluptuous" and importlib.util.find_spec("voluptuous"):
            continue
        monkeypatch.setitem(sys.modules, name, _Module(name))
    identity = lambda func: func  # noqa: E731
    sys.modules["homeassistant.core"].callback = identity
    sys.modules["homeassistant.core"].SupportsResponse = types.SimpleNamespace(OPTIONAL="optional")
    sys.modules["homeassistant.const"].Platform = types.SimpleNamespace(SENSOR="sensor")
    sys.modules["homeassistant.exceptions"].ServiceValidationError = type("ServiceValidationError", (Exception,), {})
    components = sys.modules["homeassistant.components"]
    components.websocket_api = types.SimpleNamespace(websocket_command=lambda schema: identity, async_response=identity, async_register_command=lambda hass, cmd: None,
                                                    ActiveConnection=object)
    components.persistent_notification = types.SimpleNamespace(async_create=lambda hass, message, **k: hass.notifications.append(message),
                                                              async_dismiss=lambda hass, ident: hass.notifications.append(None))

    async def register_panel(hass, **kwargs):
        hass.data["panel"] = kwargs

    components.panel_custom = types.SimpleNamespace(async_register_panel=register_panel)
    components.frontend = types.SimpleNamespace(async_remove_panel=lambda hass, url: hass.data.pop("panel", None))
    sys.modules["homeassistant.helpers.update_coordinator"].DataUpdateCoordinator = FakeCoordinator
    sys.modules["homeassistant.helpers.dispatcher"].async_dispatcher_send = lambda hass, signal: None
    sys.modules["homeassistant.helpers.event"].async_track_time_change = lambda hass, func, **when: (daily if "hour" in when else hourly).update(func=func, when=when) or (lambda: None)
    sys.modules["homeassistant.helpers.start"].async_at_started = lambda hass, func: started.update(func=func) or (lambda: None)
    sys.modules["homeassistant.util"].dt = types.SimpleNamespace(now=lambda: datetime(2027, 1, 15, 9, 30))
    sys.modules["homeassistant.util.dt"].now = lambda: datetime(2027, 1, 15, 9, 30)

    for name in [m for m in sys.modules if m == ROOT or m.startswith(ROOT + ".")]:
        monkeypatch.delitem(sys.modules, name)
    spec = importlib.util.spec_from_file_location(ROOT, f"{COMPONENT}/__init__.py", submodule_search_locations=[COMPONENT])
    module = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, ROOT, module)
    spec.loader.exec_module(module)
    module.daily, module.hourly, module.started = daily, hourly, started
    yield module
    for name in [m for m in sys.modules if m.startswith(ROOT)]:
        sys.modules.pop(name, None)


def run(coro):
    return asyncio.new_event_loop().run_until_complete(coro)


def test_setup_write_events_service_daily_unload(integration, tmp_path):
    async def scenario():
        hass, entry = FakeHass(tmp_path), FakeEntry()
        assert await integration.async_setup_entry(hass, entry) is True
        runtime = hass.data["hu_penzugyek"]["runtime"]
        assert runtime.currency == "HUF" and runtime.coordinator.data["today"] == "2027-01-15"   # a HA órája szerinti nap
        assert hass.data["panel"]["require_admin"] is True and "panel.js?v=" in hass.data["panel"]["module_url"]
        assert ("hu_penzugyek", "add_transaction") in hass.services_registered

        # websocket: olvasás, írás, a hiba szöveges válasz
        admin = FakeConnection()
        call = lambda ident, method, params=None, conn=admin: integration.ws_call(hass, conn, {"id": ident, "method": method, "params": params or {}})  # noqa: E731
        await call(1, "account_save", {"name": "Kassza", "opening_balance": 1000})
        account = admin.results[1]["id"]
        await call(2, "tx_save", {"tx": {"kind": "expense", "date": "2027-01-15", "account_id": account, "amount": 250, "partner_name": "Bolt", "lines": [{"amount": 250}]}})
        await hass.settle()
        assert admin.results[2]["id"] and hass.fired[-1][0] == "hu_penzugyek_transaction_created" and hass.fired[-1][1]["amount"] == 250.0
        assert runtime.coordinator.refreshes >= 3 and runtime.coordinator.data["total"] == 750.0     # írás után frissülnek a szenzorok
        await call(3, "tx_save", {"tx": {"kind": "expense", "date": "rossz", "account_id": account, "amount": 1}})
        assert admin.errors[3][0] == "invalid" and 3 not in admin.results
        await call(4, "nincs_ilyen")
        assert admin.errors[4][0] == "unknown_method"
        await call(5, "audit_list", {"limit": 5})
        assert admin.results[5]["items"][0]["source"] == "panel"

        # szolgáltatás: bizonylat névvel, hibánál érthető kivétel
        handler = hass.services_registered[("hu_penzugyek", "add_transaction")]
        out = await handler(types.SimpleNamespace(data={"account": "Kassza", "amount": 99.5, "partner": "Bolt"}, context=types.SimpleNamespace(user_id=None)))
        await hass.settle()
        assert out["id"] and runtime.coordinator.data["total"] == 650.5
        assert (await integration.ws_call(hass, admin, {"id": 6, "method": "audit_list", "params": {"limit": 1}})) is None and admin.results[6]["items"][0]["source"] == "szolgáltatás"
        with pytest.raises(sys.modules["homeassistant.exceptions"].ServiceValidationError):
            await handler(types.SimpleNamespace(data={"account": "Nincs ilyen", "amount": 5}, context=types.SimpleNamespace(user_id=None)))

        # napi feladat 8:00-kor: mentés készül, és csak egyszer naponta
        assert integration.daily["when"] == {"hour": 8, "minute": 0, "second": 0}
        await integration.daily["func"](None)
        await integration.daily["func"](None)
        await call(7, "backup_list")
        assert [b["reason"] for b in admin.results[7]["items"]] == ["napi"]

        # nem rendszergazda alapból semmit nem érhet el
        guest = FakeConnection(admin=False)
        await call(8, "bootstrap", conn=guest)
        assert guest.errors[8][0] == "unauthorized"

        assert await integration.async_unload_entry(hass, entry) is True
        assert "runtime" not in hass.data["hu_penzugyek"] and "panel" not in hass.data and not hass.services_registered

    run(scenario())


def test_non_admin_allowed_but_destructive_operations_stay_admin_only(integration, tmp_path):
    async def scenario():
        hass, entry = FakeHass(tmp_path), FakeEntry({"allow_non_admin": True})
        await integration.async_setup_entry(hass, entry)
        assert hass.data["panel"]["require_admin"] is False
        guest, admin = FakeConnection(admin=False), FakeConnection()
        call = lambda conn, ident, method, params=None: integration.ws_call(hass, conn, {"id": ident, "method": method, "params": params or {}})  # noqa: E731
        await call(guest, 1, "account_save", {"name": "Kassza"})
        await call(guest, 2, "backup_create")
        assert 1 in guest.results and 2 in guest.results                       # rögzíteni és menteni szabad
        name = guest.results[2]["name"]
        for ident, (method, params) in enumerate((("backup_restore", {"name": name}), ("backup_delete", {"name": name}), ("backup_download", {"name": name}),
                                                  ("import_financisto", {"data_b64": "", "replace": True}), ("doc_purge_orphans", {})), start=10):
            await call(guest, ident, method, params)
            assert guest.errors[ident][0] == "unauthorized", method            # visszaállítani, lecserélni, kivinni, véglegesen törölni nem
        await call(admin, 20, "backup_restore", {"name": name})
        assert admin.results[20]["ok"]
        await integration.async_unload_entry(hass, entry)

    run(scenario())


def _rezsi_commands(calls, state):
    """A Rezsikövető két parancsa, a valódi válaszok mezőivel, kitalált adatokkal."""
    def data(hass, connection, msg):
        calls.append(msg["type"])
        connection.send_result(msg["id"], {"haztartasok": [{"entry_id": "h1", "nev": "Ház", "fiokok": [
            {"sid": "v", "nev": "Víz", "kategoria": "rezsi"},
            {"sid": "e", "nev": "Előfizetések", "kategoria": "egyeb", "teteles": True, "tetelek": [{"kulcs": "a1", "nev": "Film TV", "szolgaltato": "Film", "osszeg_ft": 3000}]},
        ]}]})

    def statement(hass, connection, msg):
        assert msg["entry_id"] == "h1"
        paid = {"fizetve": state["paid"], "datum": "2027-01-15" if state["paid"] else None, "hatarido": "2027-01-15"}
        connection.send_result(msg["id"], {"nev": "Ház", "fiokok": [
            {"sid": "v", "nev": "Víz", "kozmu": "viz", "szolgaltato": "Vízmű", "varhato": [], "szamlak": [
                {"sorszam": "V-1", "kelte": "2027-01-02", "hatarido": "2027-01-10", "penztar_jelleg": "nyitott", "penztar_osszeg": 8000, "fizetes": {"fizetve": False, "hatarido": "2027-01-10"}}]},
            {"sid": "e", "nev": "Előfizetések", "kozmu": "elofizetes", "szolgaltato": "Egyedi", "varhato": [], "szamlak": [
                {"sorszam": "T-a1-2027-01", "kelte": "2027-01-15", "hatarido": "2027-01-15", "penztar_jelleg": "kifizetve" if state["paid"] else "nyitott", "penztar_osszeg": 3000, "fizetes": paid}]},
        ]})

    return {"hu_rezsi/adatok": (data, None), "hu_rezsi/szamla_kimutatas": (statement, None)}


def test_rezsikoveto_works_without_open_panel(integration, tmp_path):
    async def scenario():
        hass, entry = FakeHass(tmp_path), FakeEntry({"allow_non_admin": True})
        hass.rezsi_entries = [types.SimpleNamespace(entry_id="h1", disabled_by=None)]
        await integration.async_setup_entry(hass, entry)
        runtime, calls, state = hass.data["hu_penzugyek"]["runtime"], [], {"paid": False}
        # indulás: a Rezsikövető még nem töltődött be – nincs hiba, nincs teendő
        await integration.started["func"](hass)
        assert runtime.coordinator.data["due_count"] == 0
        hass.data["websocket_api"] = _rezsi_commands(calls, state)
        await integration.hourly["func"](None)
        assert calls and {(d["name"], d["state"]) for d in runtime.coordinator.data["ext_due"]} == {("Víz", "open"), ("Film TV", "open")}
        # a beszedés napján magától kifizetett lesz: nem tűnik el, hanem könyvelésre vár
        state["paid"] = True
        await integration.daily["func"](None)
        assert runtime.coordinator.data["due_count"] == 2
        text = hass.notifications[-1]
        assert text.startswith("2 számla a Rezsikövetőből") and "lejárt** (1 tétel, 8 000 HUF)" in text and "könyvelésre vár** (1 tétel, 3 000 HUF)" in text
        # a panel a friss állapotot kéri; a belső művelet a panelről nem hívható
        conn = FakeConnection()
        await integration.ws_call(hass, conn, {"id": 1, "method": "ext_refresh"})
        await integration.ws_call(hass, conn, {"id": 2, "method": "ext_sync", "params": {"snapshot": {"status": "absent"}}})
        await hass.settle()
        assert [i["state"] for i in conn.results[1]["items"]] == ["open", "paid"] and conn.errors[2][0] == "unknown_method"
        # jogosultság nélkül a frissítés sem érhető el, és a mindenkinek látszó értesítésben nincs összeg
        runtime.allow_non_admin = False
        await integration._async_notify_due(hass, push=False)
        assert hass.notifications[-1].startswith("2 számla a Rezsikövetőből.") and "HUF" not in hass.notifications[-1]
        guest = FakeConnection(admin=False)
        await integration.ws_call(hass, guest, {"id": 3, "method": "ext_refresh"})
        assert guest.errors[3][0] == "unauthorized"
        await integration.async_unload_entry(hass, entry)

    run(scenario())


def test_payment_goes_to_rezsikoveto_and_is_retried(integration, tmp_path):
    """A bizonylat fizetési napja, javítása és törlése a háttérből megy a Rezsikövetőnek; hiba után újra."""
    async def scenario():
        hass, entry = FakeHass(tmp_path), FakeEntry()
        hass.rezsi_entries = [types.SimpleNamespace(entry_id="h1", disabled_by=None)]
        sent, state = [], {"day": None, "fail": True}

        def data(hass, connection, msg):
            connection.send_result(msg["id"], {"haztartasok": [{"entry_id": "h1", "nev": "Ház", "fiokok": [{"sid": "v", "nev": "Víz", "kategoria": "rezsi"}]}]})

        def statement(hass, connection, msg):
            day = state["day"]
            connection.send_result(msg["id"], {"nev": "Ház", "kesz": state.get("ready", True), "fiokok": [{"sid": "v", "nev": "Víz", "kozmu": "viz", "szolgaltato": "Vízmű", "szamlak": [
                {"sorszam": "SZ:1", "kelte": "2027-01-02", "hatarido": "2027-01-20", "penztar_jelleg": "kifizetve" if day else "nyitott", "penztar_osszeg": 8000,
                 "fizetes": {"fizetve": bool(day), "datum": day, "hatarido": "2027-01-20"}}],
                "varhato": [{"azon": "V-2027-02", "kelte": "2027-02-02", "hatarido": "2027-02-20", "osszeg": 8000, "forras": "meres"}]}]})

        def pay(hass, connection, msg):
            if state["fail"]:
                connection.send_error(msg["id"], "nincs_otthon", "Nincs ilyen otthon.")
                return
            sent.append((msg["sorszam"], msg["fizetve"], msg["datum"]))
            state["day"] = msg["datum"]
            connection.send_result(msg["id"], {"ok": True})

        def advance(hass, connection, msg):
            connection.async_handle_exception(msg, ValueError("hiba a másik oldalon"))

        hass.data["websocket_api"] = {"hu_rezsi/adatok": (data, None), "hu_rezsi/szamla_kimutatas": (statement, None),
                                      "hu_rezsi/fizetes": (pay, None), "hu_rezsi/varhato_fizetes": (advance, None)}
        await integration.async_setup_entry(hass, entry)
        conn, count = FakeConnection(), iter(range(1, 99))

        async def call(method, params=None):
            ident = next(count)
            await integration.ws_call(hass, conn, {"id": ident, "method": method, "params": params or {}})
            await hass.settle()
            assert ident not in conn.errors, conn.errors
            return conn.results[ident]

        await integration.hourly["func"](None)
        account = (await call("account_save", {"name": "Bank"}))["id"]
        tx = {"kind": "expense", "date": "2027-01-14", "account_id": account, "amount": 8000, "partner_name": "Vízmű", "lines": [{"amount": 8000}]}
        ident = (await call("tx_save", {"tx": tx}))["id"]
        await call("ext_book", {"key": "h1:v:SZ:1", "tx_id": ident, "link_key": "h1:v"})
        assert sent == []                                                      # épp nem elérhető: nem vész el
        state["fail"] = False
        await integration.hourly["func"](None)
        assert sent == [("SZ:1", True, "2027-01-14")]
        await call("tx_save", {"tx": {**tx, "id": ident, "date": "2027-01-13"}})
        await integration.hourly["func"](None)
        assert sent[1:] == [("SZ:1", True, "2027-01-13")]                      # egyszer
        # a Rezsikövető újraindult, és még számol: a hiányos állapota nem visszavonás
        state.update(ready=False, day=None)
        await integration.hourly["func"](None)
        assert hass.data["hu_penzugyek"]["runtime"].db.call("ext_items")["notices"] == []
        state.update(ready=True, day="2027-01-13")
        await integration.hourly["func"](None)
        await call("tx_delete", {"id": ident})
        assert sent[2:] == [("SZ:1", None, None)]
        # a még meg nem érkezett számla: a másik oldal hibája nem akasztja meg a programot, később újra próbálja
        ahead = (await call("tx_save", {"tx": tx}))["id"]
        await call("ext_book", {"key": "h1:v:V-2027-02", "tx_id": ahead, "link_key": "h1:v"})
        runtime = hass.data["hu_penzugyek"]["runtime"]
        assert [p["expected"] for p in runtime.db.call("ext_pending")] == [True] and len(sent) == 3
        await integration.async_unload_entry(hass, entry)

    run(scenario())


def test_service_needs_panel_permission_and_missed_daily_job_is_made_up(integration, tmp_path):
    async def scenario():
        hass, entry = FakeHass(tmp_path), FakeEntry()
        await integration.async_setup_entry(hass, entry)
        conn, runtime = FakeConnection(), hass.data["hu_penzugyek"]["runtime"]
        users = {"a": types.SimpleNamespace(is_admin=True), "g": types.SimpleNamespace(is_admin=False)}

        async def get_user(ident):
            return users.get(ident)

        hass.auth = types.SimpleNamespace(async_get_user=get_user)
        await integration.ws_call(hass, conn, {"id": 1, "method": "account_save", "params": {"name": "Kassza"}})
        add = lambda user: hass.services_registered[("hu_penzugyek", "add_transaction")](  # noqa: E731
            types.SimpleNamespace(data={"account": "Kassza", "amount": 5}, context=types.SimpleNamespace(user_id=user)))
        assert (await add(None))["id"] and (await add("a"))["id"]
        for user in ("g", "ismeretlen"):
            with pytest.raises(sys.modules["homeassistant.exceptions"].ServiceValidationError):
                await add(user)
        runtime.allow_non_admin = True
        assert (await add("g"))["id"]
        # 8:00 után induló Home Assistant: a kimaradt napi mentés pótlódik, de csak egyszer
        for _ in range(2):
            await integration.started["func"](hass)
            await integration.ws_call(hass, conn, {"id": 2, "method": "backup_list"})
            assert [b["reason"] for b in conn.results[2]["items"]] == ["napi"]
        await hass.settle()
        await integration.async_unload_entry(hass, entry)

    run(scenario())


def test_every_admin_method_exists():
    from loader import db

    assert db.ADMIN_METHODS <= db.API_METHODS
