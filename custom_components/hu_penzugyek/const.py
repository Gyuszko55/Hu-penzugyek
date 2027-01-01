"""Állandók a Pénzügyek integrációhoz."""

DOMAIN = "hu_penzugyek"
VERSION = "0.20.0"

DB_FILE = "hu_penzugyek.db"

CONF_CURRENCY = "currency"
CONF_NOTIFY_SERVICE = "notify_service"
CONF_ALLOW_NON_ADMIN = "allow_non_admin"

SIGNAL_UPDATED = f"{DOMAIN}_updated"

PANEL_URL = DOMAIN.replace("_", "-")
PANEL_COMPONENT = "hu-penzugyek-panel"
STATIC_URL = f"/{DOMAIN}_static"
