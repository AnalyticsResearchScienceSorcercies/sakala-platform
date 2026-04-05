"""
SAKALA Hub — Database Models
SQLite schema for member enrollment, library management, merchant registry, and transactions.
Designed for offline operation at Site 0 (Cite Soleil).
"""

import sqlite3
import os

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sakala.db")


def get_db():
    """Get a database connection with row factory enabled."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")  # Better concurrent read performance
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def init_db():
    """Create all tables if they don't exist."""
    conn = get_db()
    cursor = conn.cursor()

    # --- Members ---
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS members (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            sakala_id TEXT UNIQUE NOT NULL,
            first_name TEXT NOT NULL,
            last_name TEXT NOT NULL,
            dob TEXT,                          -- ISO date string YYYY-MM-DD
            address TEXT,
            phone TEXT,
            photo_path TEXT,                   -- Relative path to photo file
            fingerprint_hash TEXT,             -- Placeholder for biometric hash
            card_status TEXT DEFAULT 'active', -- active | suspended | lost
            enrolled_date TEXT NOT NULL,       -- ISO datetime
            wallet_address TEXT                -- Future: crypto/mobile money address
        )
    """)

    # --- Books ---
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS books (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            author TEXT NOT NULL,
            isbn TEXT,
            language TEXT DEFAULT 'KR',        -- EN | FR | KR (Kreyol)
            category TEXT,                     -- fiction | history | health | skills | children | reference
            status TEXT DEFAULT 'available',   -- available | checked_out | lost
            added_date TEXT NOT NULL            -- ISO datetime
        )
    """)

    # --- Checkouts ---
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS checkouts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            member_id INTEGER NOT NULL,
            book_id INTEGER NOT NULL,
            checkout_date TEXT NOT NULL,        -- ISO datetime
            due_date TEXT NOT NULL,             -- ISO datetime
            return_date TEXT,                   -- NULL if still checked out
            FOREIGN KEY (member_id) REFERENCES members(id),
            FOREIGN KEY (book_id) REFERENCES books(id)
        )
    """)

    # --- Merchants ---
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS merchants (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            business_name TEXT NOT NULL,
            owner_name TEXT NOT NULL,
            address TEXT,
            phone TEXT,
            category TEXT,                      -- food | transport | pharmacy | market | services | other
            qr_code TEXT,                       -- Path to QR code image
            nfc_reader_issued INTEGER DEFAULT 0,-- Boolean: 1 if NFC reader assigned
            registered_date TEXT NOT NULL,       -- ISO datetime
            status TEXT DEFAULT 'pending'        -- active | pending | suspended
        )
    """)

    # --- Transactions ---
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            member_id INTEGER NOT NULL,
            merchant_id INTEGER,
            amount REAL NOT NULL,
            type TEXT NOT NULL,                 -- payment | payroll | topup
            timestamp TEXT NOT NULL,            -- ISO datetime
            FOREIGN KEY (member_id) REFERENCES members(id),
            FOREIGN KEY (merchant_id) REFERENCES merchants(id)
        )
    """)

    conn.commit()
    conn.close()
    print(f"[SAKALA] Database initialized at {DB_PATH}")


if __name__ == "__main__":
    init_db()
    print("[SAKALA] Tables created successfully.")
