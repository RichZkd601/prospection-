import sqlite3
import logging
from contextlib import contextmanager
from datetime import datetime, timezone

import config

log = logging.getLogger(__name__)

SCHEMA = """
CREATE TABLE IF NOT EXISTS prospects (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    linkedin_url        TEXT UNIQUE NOT NULL,
    public_id           TEXT,
    profile_urn         TEXT,
    first_name          TEXT,
    last_name           TEXT,
    headline            TEXT,
    summary             TEXT,
    status              TEXT NOT NULL DEFAULT 'PENDING',
    conversation_urn    TEXT,
    connection_sent_at  TEXT,
    connected_at        TEXT,
    j0_sent_at          TEXT,
    j2_sent_at          TEXT,
    j7_sent_at          TEXT,
    calendly_sent_at    TEXT,
    rdv_booked_at       TEXT,
    closed_at           TEXT,
    notes               TEXT,
    created_at          TEXT NOT NULL DEFAULT (datetime('now','utc')),
    updated_at          TEXT NOT NULL DEFAULT (datetime('now','utc'))
);

CREATE TABLE IF NOT EXISTS messages (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    prospect_id  INTEGER NOT NULL,
    direction    TEXT NOT NULL,  -- SENT | RECEIVED
    content      TEXT NOT NULL,
    intent       TEXT,
    sent_at      TEXT NOT NULL,
    created_at   TEXT NOT NULL DEFAULT (datetime('now','utc')),
    FOREIGN KEY (prospect_id) REFERENCES prospects(id)
);

CREATE TABLE IF NOT EXISTS daily_stats (
    id                    INTEGER PRIMARY KEY AUTOINCREMENT,
    date                  TEXT UNIQUE NOT NULL,
    connections_sent      INTEGER NOT NULL DEFAULT 0,
    connections_accepted  INTEGER NOT NULL DEFAULT 0,
    j0_sent               INTEGER NOT NULL DEFAULT 0,
    j2_sent               INTEGER NOT NULL DEFAULT 0,
    j7_sent               INTEGER NOT NULL DEFAULT 0,
    ai_responses_sent     INTEGER NOT NULL DEFAULT 0,
    rdv_proposed          INTEGER NOT NULL DEFAULT 0,
    rdv_booked            INTEGER NOT NULL DEFAULT 0,
    created_at            TEXT NOT NULL DEFAULT (datetime('now','utc'))
);
"""

# Statuts possibles d'un prospect
class Status:
    PENDING            = "PENDING"           # dans la liste cible, connexion non envoyée
    CONNECTION_SENT    = "CONNECTION_SENT"   # invitation envoyée
    CONNECTED          = "CONNECTED"         # connexion acceptée, J0 non encore envoyé
    J0_SENT            = "J0_SENT"           # premier message envoyé
    J2_SENT            = "J2_SENT"           # relance J2 envoyée
    J7_SENT            = "J7_SENT"           # dernière relance J7 envoyée
    ENGAGED            = "ENGAGED"           # prospect a répondu
    RDV_PROPOSED       = "RDV_PROPOSED"      # RDV proposé
    CALENDLY_SENT      = "CALENDLY_SENT"     # lien Calendly envoyé
    RDV_BOOKED         = "RDV_BOOKED"        # RDV confirmé
    CLOSED_SOFT        = "CLOSED_SOFT"       # refus poli — peut être recontacté plus tard
    CLOSED_HARD        = "CLOSED_HARD"       # refus catégorique — ne plus contacter


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _today() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


@contextmanager
def _conn():
    con = sqlite3.connect(config.DB_PATH, detect_types=sqlite3.PARSE_DECLTYPES)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA journal_mode=WAL")
    con.execute("PRAGMA foreign_keys=ON")
    try:
        yield con
        con.commit()
    except Exception:
        con.rollback()
        raise
    finally:
        con.close()


def init_db():
    with _conn() as con:
        con.executescript(SCHEMA)
    log.info("Base de données initialisée.")


# ─── Prospects ────────────────────────────────────────────────────────────────

def upsert_prospect(linkedin_url: str, **kwargs) -> int:
    with _conn() as con:
        existing = con.execute(
            "SELECT id FROM prospects WHERE linkedin_url = ?", (linkedin_url,)
        ).fetchone()
        if existing:
            if kwargs:
                sets = ", ".join(f"{k} = ?" for k in kwargs)
                vals = list(kwargs.values()) + [_now(), linkedin_url]
                con.execute(
                    f"UPDATE prospects SET {sets}, updated_at = ? WHERE linkedin_url = ?",
                    vals,
                )
            return existing["id"]
        fields = ["linkedin_url"] + list(kwargs.keys())
        placeholders = ", ".join("?" * len(fields))
        values = [linkedin_url] + list(kwargs.values())
        cur = con.execute(
            f"INSERT INTO prospects ({', '.join(fields)}) VALUES ({placeholders})",
            values,
        )
        return cur.lastrowid


def update_prospect(prospect_id: int, **kwargs):
    if not kwargs:
        return
    with _conn() as con:
        sets = ", ".join(f"{k} = ?" for k in kwargs)
        vals = list(kwargs.values()) + [_now(), prospect_id]
        con.execute(
            f"UPDATE prospects SET {sets}, updated_at = ? WHERE id = ?", vals
        )


def get_prospect(prospect_id: int) -> dict | None:
    with _conn() as con:
        row = con.execute(
            "SELECT * FROM prospects WHERE id = ?", (prospect_id,)
        ).fetchone()
        return dict(row) if row else None


def get_prospect_by_url(linkedin_url: str) -> dict | None:
    with _conn() as con:
        row = con.execute(
            "SELECT * FROM prospects WHERE linkedin_url = ?", (linkedin_url,)
        ).fetchone()
        return dict(row) if row else None


def get_prospect_by_urn(profile_urn: str) -> dict | None:
    with _conn() as con:
        row = con.execute(
            "SELECT * FROM prospects WHERE profile_urn = ?", (profile_urn,)
        ).fetchone()
        return dict(row) if row else None


def get_prospects_by_status(status: str) -> list[dict]:
    with _conn() as con:
        rows = con.execute(
            "SELECT * FROM prospects WHERE status = ? ORDER BY updated_at ASC",
            (status,),
        ).fetchall()
        return [dict(r) for r in rows]


def get_prospects_pending_j2() -> list[dict]:
    """Prospects qui n'ont pas répondu depuis J0 et dont J2 est dû."""
    threshold = f"datetime('now', '-{config.J2_DELAY_HOURS} hours')"
    with _conn() as con:
        rows = con.execute(
            f"""
            SELECT * FROM prospects
            WHERE status = '{Status.J0_SENT}'
              AND j0_sent_at <= {threshold}
              AND j2_sent_at IS NULL
            """,
        ).fetchall()
        return [dict(r) for r in rows]


def get_prospects_pending_j7() -> list[dict]:
    """Prospects qui n'ont pas répondu depuis J2 et dont J7 est dû."""
    threshold = f"datetime('now', '-{config.J7_DELAY_HOURS - config.J2_DELAY_HOURS} hours')"
    with _conn() as con:
        rows = con.execute(
            f"""
            SELECT * FROM prospects
            WHERE status = '{Status.J2_SENT}'
              AND j2_sent_at <= {threshold}
              AND j7_sent_at IS NULL
            """,
        ).fetchall()
        return [dict(r) for r in rows]


def count_connections_sent_today() -> int:
    with _conn() as con:
        row = con.execute(
            "SELECT COUNT(*) AS n FROM prospects "
            "WHERE connection_sent_at >= date('now','utc')"
        ).fetchone()
        return row["n"] if row else 0


# ─── Messages ─────────────────────────────────────────────────────────────────

def save_message(prospect_id: int, direction: str, content: str, intent: str = None, sent_at: str = None):
    with _conn() as con:
        con.execute(
            "INSERT INTO messages (prospect_id, direction, content, intent, sent_at) VALUES (?,?,?,?,?)",
            (prospect_id, direction, content, intent, sent_at or _now()),
        )


def get_conversation_history(prospect_id: int) -> list[dict]:
    with _conn() as con:
        rows = con.execute(
            "SELECT direction, content, sent_at FROM messages "
            "WHERE prospect_id = ? ORDER BY sent_at ASC",
            (prospect_id,),
        ).fetchall()
        return [dict(r) for r in rows]


# ─── Statistiques journalières ───────────────────────────────────────────────

def _ensure_today_stats():
    today = _today()
    with _conn() as con:
        con.execute(
            "INSERT OR IGNORE INTO daily_stats (date) VALUES (?)", (today,)
        )


def increment_stat(field: str, amount: int = 1):
    _ensure_today_stats()
    today = _today()
    with _conn() as con:
        con.execute(
            f"UPDATE daily_stats SET {field} = {field} + ? WHERE date = ?",
            (amount, today),
        )


def get_stats(date: str = None) -> dict | None:
    target = date or _today()
    with _conn() as con:
        row = con.execute(
            "SELECT * FROM daily_stats WHERE date = ?", (target,)
        ).fetchone()
        return dict(row) if row else None


def get_all_active_prospects() -> list[dict]:
    closed = (Status.CLOSED_SOFT, Status.CLOSED_HARD, Status.RDV_BOOKED)
    placeholders = ", ".join("?" * len(closed))
    with _conn() as con:
        rows = con.execute(
            f"SELECT * FROM prospects WHERE status NOT IN ({placeholders}) ORDER BY updated_at DESC",
            closed,
        ).fetchall()
        return [dict(r) for r in rows]
