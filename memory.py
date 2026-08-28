"""Memória persistente do JARVIS: SQLite com busca full-text (FTS5).

Guarda fatos que o usuário pede para lembrar e permite recuperá-los por
relevância para injetar no contexto da conversa.
"""
from __future__ import annotations

import sqlite3
import time
from dataclasses import dataclass
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS facts (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    content   TEXT NOT NULL,
    kind      TEXT NOT NULL DEFAULT 'fact',
    created_at REAL NOT NULL
);

-- content='facts' mantém o índice sincronizado sem duplicar o texto.
CREATE VIRTUAL TABLE IF NOT EXISTS facts_fts
    USING fts5(content, kind, content='facts', content_rowid='id');

CREATE TRIGGER IF NOT EXISTS facts_ai AFTER INSERT ON facts BEGIN
    INSERT INTO facts_fts(rowid, content, kind) VALUES (new.id, new.content, new.kind);
END;
CREATE TRIGGER IF NOT EXISTS facts_ad AFTER DELETE ON facts BEGIN
    INSERT INTO facts_fts(facts_fts, rowid, content, kind)
        VALUES ('delete', old.id, old.content, old.kind);
END;
CREATE TRIGGER IF NOT EXISTS facts_au AFTER UPDATE ON facts BEGIN
    INSERT INTO facts_fts(facts_fts, rowid, content, kind)
        VALUES ('delete', old.id, old.content, old.kind);
    INSERT INTO facts_fts(rowid, content, kind) VALUES (new.id, new.content, new.kind);
END;

CREATE TABLE IF NOT EXISTS tasks (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    title     TEXT NOT NULL,
    priority  TEXT NOT NULL DEFAULT 'normal',
    due       TEXT,
    done      INTEGER NOT NULL DEFAULT 0,
    created_at REAL NOT NULL
);
"""


@dataclass(frozen=True)
class Fact:
    id: int
    content: str
    kind: str
    created_at: float


@dataclass(frozen=True)
class Task:
    id: int
    title: str
    priority: str
    due: str | None
    done: bool
    created_at: float


def _fts_query(text: str) -> str:
    """Converte texto livre em query FTS5 segura.

    O usuário fala em linguagem natural; caracteres como aspas, '*' e '-' têm
    significado sintático no FTS5 e derrubariam a query com erro. Extraímos só
    os tokens alfanuméricos e ligamos com OR.
    """
    tokens = ["".join(c for c in w if c.isalnum()) for w in text.split()]
    tokens = [t for t in tokens if t]
    if not tokens:
        return ""
    return " OR ".join(f'"{t}"' for t in tokens)


class Memory:
    def __init__(self, path: str | Path = "jarvis.db") -> None:
        self.path = str(path)
        self.conn = sqlite3.connect(self.path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(SCHEMA)
        self.conn.commit()

    # ---------- fatos ----------
    def remember(self, content: str, kind: str = "fact") -> int:
        content = content.strip()
        if not content:
            raise ValueError("conteúdo vazio")
        cur = self.conn.execute(
            "INSERT INTO facts (content, kind, created_at) VALUES (?, ?, ?)",
            (content, kind, time.time()),
        )
        self.conn.commit()
        return int(cur.lastrowid)

    def recall(self, query: str, limit: int = 5) -> list[Fact]:
        """Busca por relevância (bm25). Sem termos utilizáveis, devolve vazio."""
        match = _fts_query(query)
        if not match:
            return []
        rows = self.conn.execute(
            """
            SELECT f.id, f.content, f.kind, f.created_at
            FROM facts_fts JOIN facts f ON f.id = facts_fts.rowid
            WHERE facts_fts MATCH ?
            ORDER BY bm25(facts_fts), f.created_at DESC
            LIMIT ?
            """,
            (match, limit),
        ).fetchall()
        return [Fact(r["id"], r["content"], r["kind"], r["created_at"]) for r in rows]

    def recent(self, limit: int = 10) -> list[Fact]:
        rows = self.conn.execute(
            "SELECT id, content, kind, created_at FROM facts ORDER BY created_at DESC LIMIT ?",
            (limit,),
        ).fetchall()
        return [Fact(r["id"], r["content"], r["kind"], r["created_at"]) for r in rows]

    def forget(self, fact_id: int) -> bool:
        cur = self.conn.execute("DELETE FROM facts WHERE id = ?", (fact_id,))
        self.conn.commit()
        return cur.rowcount > 0

    # ---------- tarefas ----------
    def add_task(self, title: str, priority: str = "normal", due: str | None = None) -> int:
        cur = self.conn.execute(
            "INSERT INTO tasks (title, priority, due, created_at) VALUES (?, ?, ?, ?)",
            (title.strip(), priority, due, time.time()),
        )
        self.conn.commit()
        return int(cur.lastrowid)

    def open_tasks(self, limit: int = 20) -> list[Task]:
        rows = self.conn.execute(
            "SELECT * FROM tasks WHERE done = 0 ORDER BY created_at DESC LIMIT ?", (limit,)
        ).fetchall()
        return [
            Task(r["id"], r["title"], r["priority"], r["due"], bool(r["done"]), r["created_at"])
            for r in rows
        ]

    def complete_task(self, task_id: int) -> bool:
        cur = self.conn.execute("UPDATE tasks SET done = 1 WHERE id = ?", (task_id,))
        self.conn.commit()
        return cur.rowcount > 0

    def close(self) -> None:
        self.conn.close()
