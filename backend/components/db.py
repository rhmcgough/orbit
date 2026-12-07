# db.py
# initializes the database for orbit.

import sqlite3
import sys



# =====================================
# Schema_Statements
# =====================================
SCHEMA_STATEMENTS = [
    "PRAGMA foreign_keys = ON;",

    """
    CREATE TABLE IF NOT EXISTS users (
        uid             TEXT PRIMARY KEY,
        email_address   TEXT NOT NULL UNIQUE,
        password        VARCHAR (255) NOT NULL,
        display_name    TEXT NOT NULL,
        bio             TEXT,
        interests       TEXT DEFAULT '[]',
        created_at      TEXT NOT NULL DEFAULT (datetime('now')),
        failed_attempts INTEGER NOT NULL DEFAULT 0,
        locked_until    TEXT
    );
    """,


    """
    CREATE TABLE IF NOT EXISTS locations (
        id              TEXT PRIMARY KEY,
        submitted_by    TEXT REFERENCES users(uid) ON DELETE SET NULL,
        name            TEXT NOT NULL,
        description     TEXT,
        category        TEXT NOT NULL,
        hobby_tags      TEXT DEFAULT '[]',
        atmosphere_tags TEXT DEFAULT '[]',
        address         TEXT,
        latitude        REAL NOT NULL,
        longitude       REAL NOT NULL,
        hours           TEXT,
        price_level     INTEGER CHECK (price_level BETWEEN 1 AND 4),
        accessibility   TEXT,
        tips            TEXT,
        status          TEXT NOT NULL DEFAULT 'active',
        created_at      TEXT NOT NULL DEFAULT (datetime('now'))
    );
    """,

 
    """
    CREATE TABLE IF NOT EXISTS reviews (
        id              TEXT PRIMARY KEY,
        location_id     TEXT NOT NULL REFERENCES locations(id) ON DELETE CASCADE,
        user_id         TEXT NOT NULL REFERENCES users(uid) ON DELETE CASCADE,
        rating          INTEGER NOT NULL CHECK (rating BETWEEN 1 AND 5),
        body            TEXT,
        created_at      TEXT NOT NULL DEFAULT (datetime('now')),
        UNIQUE (location_id, user_id)
    );
    """,


    """
    CREATE TABLE IF NOT EXISTS events (
        id              TEXT PRIMARY KEY,
        location_id     TEXT NOT NULL REFERENCES locations(id) ON DELETE CASCADE,
        host_id         TEXT NOT NULL REFERENCES users(uid) ON DELETE CASCADE,
        title           TEXT NOT NULL,
        description     TEXT,
        start_time      TEXT NOT NULL,
        end_time        TEXT,
        created_at      TEXT NOT NULL DEFAULT (datetime('now'))
    );
    """,
 
 
    """
    CREATE TABLE IF NOT EXISTS rsvps (
        event_id        TEXT NOT NULL REFERENCES events(id) ON DELETE CASCADE,
        user_id         TEXT NOT NULL REFERENCES users(uid) ON DELETE CASCADE,
        status          TEXT NOT NULL DEFAULT 'going',
        created_at      TEXT NOT NULL DEFAULT (datetime('now')),
        PRIMARY KEY (event_id, user_id)
    );
    """,
 

    """
    CREATE TABLE IF NOT EXISTS bookmarks (
        user_id         TEXT NOT NULL REFERENCES users(uid) ON DELETE CASCADE,
        location_id     TEXT NOT NULL REFERENCES locations(id) ON DELETE CASCADE,
        created_at      TEXT NOT NULL DEFAULT (datetime('now')),
        PRIMARY KEY (user_id, location_id)
    );
    """,


    """
    CREATE TABLE IF NOT EXISTS reports (
        id              TEXT PRIMARY KEY,
        reporter_id     TEXT NOT NULL REFERENCES users(uid) ON DELETE CASCADE,
        target_type     TEXT NOT NULL CHECK (target_type IN ('location', 'review', 'event')),
        target_id       TEXT NOT NULL,
        reason          TEXT NOT NULL,
        status          TEXT NOT NULL DEFAULT 'open',
        created_at      TEXT NOT NULL DEFAULT (datetime('now')),
        UNIQUE (reporter_id, target_type, target_id)
    );
    """
]




# A connection for backend/api.py: rows act like dicts, and foreign keys are on
# (SQLite turns them off for every new connection, which stops ON DELETE CASCADE working).
def get_connection():
    conn = sqlite3.connect("orbit.db")
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


# =====================================
# init_db()
#
# Initialize the database using the
# schema statements above.
# =====================================
def init_db():
    conn = sqlite3.connect("orbit.db")
    try:
        try:
            for i in SCHEMA_STATEMENTS:
                conn.execute(i)

            # Patch: databases made before the tips column existed get it added.
            columns = [row[1] for row in conn.execute("PRAGMA table_info(locations)")]
            if "tips" not in columns:
                conn.execute("ALTER TABLE locations ADD COLUMN tips TEXT")

            conn.commit()
        finally:
            conn.close()
            print("[db.py] Schema initialized successfully\n")
    
    except sqlite3.Error as e:
        print(f"[db.py] Database error: '{e}',\n exiting...")
        sys.exit(1)


# =====================================
# Entry Point, please don't touch this!
# =====================================
if __name__ == "__main__":
    init_db()