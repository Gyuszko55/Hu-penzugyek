"""Az adatbázis sémája és verziója."""

from __future__ import annotations

SCHEMA_VERSION = 21

_SCHEMA = """
CREATE TABLE IF NOT EXISTS accounts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    type TEXT NOT NULL DEFAULT 'bank',
    opening_balance INTEGER NOT NULL DEFAULT 0,
    archived INTEGER NOT NULL DEFAULT 0,
    currency TEXT NOT NULL DEFAULT '',
    credit_limit INTEGER NOT NULL DEFAULT 0,
    info TEXT NOT NULL DEFAULT '',
    position INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS partners (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    archived INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS cost_centers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    archived INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS categories (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    archived INTEGER NOT NULL DEFAULT 0,
    parent_id INTEGER REFERENCES categories(id)
);
CREATE TABLE IF NOT EXISTS locations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    archived INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS schedules (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    kind TEXT NOT NULL,
    account_id INTEGER NOT NULL REFERENCES accounts(id),
    to_account_id INTEGER REFERENCES accounts(id),
    partner_id INTEGER REFERENCES partners(id),
    amount INTEGER NOT NULL,
    lines TEXT NOT NULL DEFAULT '[]',
    freq TEXT NOT NULL DEFAULT 'monthly',
    interval_n INTEGER NOT NULL DEFAULT 1,
    anchor_day INTEGER NOT NULL DEFAULT 1,
    next_due TEXT NOT NULL,
    end_date TEXT,
    active INTEGER NOT NULL DEFAULT 1,
    note TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS transactions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT NOT NULL,
    kind TEXT NOT NULL,
    account_id INTEGER NOT NULL REFERENCES accounts(id),
    to_account_id INTEGER REFERENCES accounts(id),
    partner_id INTEGER REFERENCES partners(id),
    amount INTEGER NOT NULL,
    note TEXT NOT NULL DEFAULT '',
    schedule_id INTEGER REFERENCES schedules(id) ON DELETE SET NULL,
    created_at TEXT NOT NULL,
    location_id INTEGER REFERENCES locations(id),
    to_amount INTEGER,
    time TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'UR',
    orig_currency TEXT NOT NULL DEFAULT '',
    orig_amount INTEGER,
    voucher_for INTEGER REFERENCES transactions(id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS lines (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    transaction_id INTEGER NOT NULL REFERENCES transactions(id) ON DELETE CASCADE,
    category_id INTEGER REFERENCES categories(id),
    cost_center_id INTEGER REFERENCES cost_centers(id),
    amount INTEGER NOT NULL,
    note TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS rates (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    currency TEXT NOT NULL,
    date TEXT NOT NULL,
    rate REAL NOT NULL,
    UNIQUE (currency, date)
);
CREATE TABLE IF NOT EXISTS budgets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    amount INTEGER NOT NULL,
    archived INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS budget_categories (
    budget_id INTEGER NOT NULL REFERENCES budgets(id) ON DELETE CASCADE,
    category_id INTEGER NOT NULL REFERENCES categories(id),
    PRIMARY KEY (budget_id, category_id)
);
CREATE TABLE IF NOT EXISTS documents (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tx_id INTEGER REFERENCES transactions(id) ON DELETE SET NULL,
    orig_tx_id INTEGER,
    name TEXT NOT NULL,
    stored TEXT NOT NULL,
    mime TEXT NOT NULL,
    size INTEGER NOT NULL,
    sha256 TEXT NOT NULL,
    created TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_documents_tx ON documents (tx_id);
CREATE TABLE IF NOT EXISTS wealth_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    side TEXT NOT NULL CHECK (side IN ('asset', 'liability')),
    kind TEXT NOT NULL DEFAULT 'other',
    currency TEXT NOT NULL,
    note TEXT NOT NULL DEFAULT '',
    archived INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS wealth_values (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    item_id INTEGER NOT NULL REFERENCES wealth_items(id) ON DELETE CASCADE,
    date TEXT NOT NULL,
    value INTEGER NOT NULL,
    UNIQUE (item_id, date)
);
CREATE TABLE IF NOT EXISTS import_batches (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    at TEXT NOT NULL,
    account_id INTEGER REFERENCES accounts(id) ON DELETE SET NULL,
    filename TEXT NOT NULL DEFAULT '',
    row_count INTEGER NOT NULL DEFAULT 0,
    undone INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS import_rows (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    batch_id INTEGER NOT NULL REFERENCES import_batches(id) ON DELETE CASCADE,
    account_id INTEGER REFERENCES accounts(id) ON DELETE CASCADE,
    hash TEXT NOT NULL,
    tx_id INTEGER
);
CREATE INDEX IF NOT EXISTS idx_import_rows_hash ON import_rows (account_id, hash);
CREATE TABLE IF NOT EXISTS goals (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    target INTEGER NOT NULL,
    account_id INTEGER REFERENCES accounts(id) ON DELETE SET NULL,
    saved INTEGER NOT NULL DEFAULT 0,
    target_date TEXT NOT NULL DEFAULT '',
    note TEXT NOT NULL DEFAULT '',
    archived INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS audit_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    at TEXT NOT NULL,
    entity TEXT NOT NULL,
    entity_id INTEGER,
    action TEXT NOT NULL,
    label TEXT NOT NULL DEFAULT '',
    summary TEXT NOT NULL DEFAULT '',
    old_data TEXT,
    new_data TEXT,
    source TEXT NOT NULL DEFAULT '',
    restored_id INTEGER
);
CREATE INDEX IF NOT EXISTS idx_audit_entity ON audit_log (entity, entity_id);
CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS ext_booked (
    key TEXT PRIMARY KEY,
    tx_id INTEGER NOT NULL REFERENCES transactions(id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS ext_skipped (
    key TEXT PRIMARY KEY
);
CREATE TABLE IF NOT EXISTS ext_manual (
    key TEXT PRIMARY KEY
);
CREATE TABLE IF NOT EXISTS ext_agreed (
    key TEXT PRIMARY KEY,
    tx_on TEXT,
    ext_on TEXT,
    withdrawn INTEGER NOT NULL DEFAULT 0,
    prepaid INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS ext_links (
    key TEXT PRIMARY KEY,
    account_id INTEGER REFERENCES accounts(id) ON DELETE SET NULL,
    category_id INTEGER REFERENCES categories(id) ON DELETE SET NULL,
    cost_center_id INTEGER REFERENCES cost_centers(id) ON DELETE SET NULL
);
CREATE TABLE IF NOT EXISTS schedule_occ (
    schedule_id INTEGER NOT NULL REFERENCES schedules(id) ON DELETE CASCADE,
    date TEXT NOT NULL,
    status TEXT NOT NULL,
    moved_to TEXT,
    PRIMARY KEY (schedule_id, date)
);
CREATE TABLE IF NOT EXISTS budget_cost_centers (
    budget_id INTEGER NOT NULL REFERENCES budgets(id) ON DELETE CASCADE,
    cost_center_id INTEGER NOT NULL REFERENCES cost_centers(id),
    PRIMARY KEY (budget_id, cost_center_id)
);
CREATE INDEX IF NOT EXISTS idx_tx_date ON transactions(date);
CREATE INDEX IF NOT EXISTS idx_tx_account ON transactions(account_id);
CREATE INDEX IF NOT EXISTS idx_lines_tx ON lines(transaction_id);
CREATE UNIQUE INDEX IF NOT EXISTS idx_cat_unique ON categories(COALESCE(parent_id, 0), name);
"""

_MIGRATE_V1 = """
BEGIN;
ALTER TABLE accounts ADD COLUMN currency TEXT NOT NULL DEFAULT '';
CREATE TABLE categories_new (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    archived INTEGER NOT NULL DEFAULT 0,
    parent_id INTEGER REFERENCES categories(id)
);
INSERT INTO categories_new (id, name, archived) SELECT id, name, archived FROM categories;
DROP TABLE categories;
ALTER TABLE categories_new RENAME TO categories;
CREATE TABLE IF NOT EXISTS locations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    archived INTEGER NOT NULL DEFAULT 0
);
ALTER TABLE transactions ADD COLUMN location_id INTEGER REFERENCES locations(id);
ALTER TABLE transactions ADD COLUMN to_amount INTEGER;
COMMIT;
"""
