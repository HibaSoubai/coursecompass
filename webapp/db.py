"""SQLite : comptes, profil, conversations, profils simulés. Les champs structurés sont en JSON."""
import json, sqlite3

SCHEMA = """
CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, username TEXT UNIQUE COLLATE NOCASE NOT NULL,
  password TEXT NOT NULL, profile TEXT NOT NULL DEFAULT '{}');
CREATE TABLE IF NOT EXISTS conversations(id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users ON DELETE CASCADE,
  created TEXT DEFAULT CURRENT_TIMESTAMP, state TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS sim_profiles(id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users ON DELETE CASCADE,
  data TEXT NOT NULL);
"""

class DB:
    def __init__(self, path):
        self.path = str(path)
        with self.connect() as c:
            c.executescript(SCHEMA)

    def connect(self):
        c = sqlite3.connect(self.path, timeout=10)
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA foreign_keys = ON")
        return c

    def run(self, sql, *args):
        c = self.connect()
        try:
            with c:
                cur = c.execute(sql, args)
                return cur.fetchall() if cur.description else cur.lastrowid
        finally:
            c.close()

dumps = lambda x: json.dumps(x, ensure_ascii=False)
loads = json.loads
