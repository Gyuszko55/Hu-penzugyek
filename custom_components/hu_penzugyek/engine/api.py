"""A kívülről hívható műveletek listája (olvasó és író)."""

from __future__ import annotations

READ_METHODS = {
    "bootstrap",
    "summary",
    "tx_list",
    "tx_get",
    "tx_export",
    "account_history",
    "backup_list",
    "audit_list",
    "goal_list",
    "doc_list",
    "doc_get",
    "doc_orphans",
    "wealth_list",
    "net_worth",
    "bank_preview",
    "bank_batches",
    "cashflow",
    "backup_download",
    "health",
    "partner_defaults",
    "schedule_list",
    "forecast",
    "report",
    "report_monthly",
    "month_review",
    "print_cashbook",
    "print_journal",
    "rate_list",
    "statement",
    "entries",
    "budget_list",
    "ext_state",
    "ext_items",
}
WRITE_METHODS = {
    "account_save",
    "account_order",
    "account_delete",
    "master_save",
    "master_delete",
    "tx_save",
    "tx_delete",
    "quick_add",
    "schedule_save",
    "schedule_delete",
    "schedule_confirm",
    "schedule_skip",
    "ext_sync",
    "ext_skip",
    "ext_skip_clear",
    "schedule_ext_force",
    "backup_create",
    "tx_restore",
    "goal_save",
    "doc_add",
    "doc_delete",
    "doc_purge_orphans",
    "wealth_save",
    "wealth_value_save",
    "wealth_value_delete",
    "wealth_delete",
    "bank_commit",
    "bank_undo",
    "goal_delete",
    "backup_delete",
    "backup_restore",
    "import_financisto",
    "rate_save",
    "rate_delete",
    "budget_save",
    "budget_delete",
    "schedule_postpone",
    "schedule_close",
    "ext_book",
    "setting_save",
}
API_METHODS = READ_METHODS | WRITE_METHODS

# Ezeket csak az integráció hívhatja, a panelről (websocketen) nem érhetők el.
INTERNAL_METHODS = frozenset({"ext_sync"})

# Ezek akkor is csak rendszergazdának járnak, ha a panel mindenkinek engedélyezve van:
# a teljes adatállományt cserélik le, viszik ki, vagy véglegesen törölnek.
ADMIN_METHODS = frozenset(
    {
        "backup_restore",
        "backup_delete",
        "backup_download",
        "import_financisto",
        "doc_purge_orphans",
    }
)
