"""
Steve AI Assistant – Database Module
=====================================
SQLite-based local database for persistent storage.
Handles conversations, memories, notes, todos, reminders, and more.
"""

import sqlite3
import json
import logging
from datetime import datetime, timedelta
from typing import List, Dict, Optional, Any, Tuple
from pathlib import Path
from contextlib import contextmanager

from config import PATHS, logger, cipher, settings


class Database:
    """SQLite database manager for Steve's persistent storage."""

    def __init__(self, db_path: Optional[Path] = None):
        self.db_path = db_path or PATHS["database"]
        self._init_db()

    def _get_connection(self) -> sqlite3.Connection:
        """Create and return a database connection."""
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA foreign_keys=ON;")
        return conn

    @contextmanager
    def _connect(self):
        """Context manager for database connections."""
        conn = self._get_connection()
        try:
            yield conn
            conn.commit()
        except Exception as e:
            conn.rollback()
            logger.error(f"Database error: {e}")
            raise
        finally:
            conn.close()

    def _init_db(self) -> None:
        """Initialize database tables."""
        with self._connect() as conn:
            cursor = conn.cursor()

            # Conversations
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS conversations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id TEXT NOT NULL,
                    role TEXT NOT NULL CHECK(role IN ('user', 'assistant', 'system')),
                    content TEXT NOT NULL,
                    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                    metadata TEXT DEFAULT '{}'
                )
            """)

            # Memories
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS memories (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    key TEXT UNIQUE NOT NULL,
                    value TEXT NOT NULL,
                    category TEXT DEFAULT 'general',
                    importance INTEGER DEFAULT 1,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    expires_at DATETIME NULL
                )
            """)

            # Notes
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS notes (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    content TEXT NOT NULL,
                    tags TEXT DEFAULT '',
                    pinned INTEGER DEFAULT 0,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            """)

            # Todos
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS todos (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    description TEXT DEFAULT '',
                    priority INTEGER DEFAULT 1,
                    completed INTEGER DEFAULT 0,
                    due_date DATETIME NULL,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    completed_at DATETIME NULL
                )
            """)

            # Reminders
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS reminders (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    message TEXT NOT NULL,
                    reminder_time DATETIME NOT NULL,
                    repeat_interval TEXT DEFAULT 'once',
                    is_active INTEGER DEFAULT 1,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            """)

            # Alarms
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS alarms (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    label TEXT DEFAULT 'Alarm',
                    time TEXT NOT NULL,
                    days TEXT DEFAULT '[]',
                    is_active INTEGER DEFAULT 1,
                    sound TEXT DEFAULT 'default',
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            """)

            # System commands / automation history
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS automation_log (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    command TEXT NOT NULL,
                    action TEXT NOT NULL,
                    status TEXT DEFAULT 'success',
                    result TEXT DEFAULT '',
                    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            """)

            # User preferences
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS preferences (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL,
                    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            """)

            # Indexes
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_conversations_session
                ON conversations(session_id)
            """)
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_memories_key
                ON memories(key)
            """)
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_reminders_time
                ON reminders(reminder_time)
            """)

            logger.info("Database initialized successfully.")

    # ─── Conversation Methods ────────────────────────────────────────────────

    def add_conversation(self, session_id: str, role: str, content: str,
                         metadata: Optional[Dict] = None) -> int:
        """Add a message to conversation history."""
        with self._connect() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "INSERT INTO conversations (session_id, role, content, metadata) VALUES (?, ?, ?, ?)",
                (session_id, role, content, json.dumps(metadata or {}))
            )
            logger.debug(f"Conversation added: {session_id}/{role}")
            return cursor.lastrowid

    def get_conversation_history(self, session_id: str,
                                 limit: int = 50) -> List[Dict[str, Any]]:
        """Retrieve conversation history."""
        with self._connect() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT role, content, timestamp FROM conversations "
                "WHERE session_id = ? ORDER BY timestamp DESC LIMIT ?",
                (session_id, limit)
            )
            rows = cursor.fetchall()
            return [
                {"role": row["role"], "content": row["content"],
                 "timestamp": row["timestamp"]}
                for row in reversed(rows)
            ]

    def clear_conversations(self, session_id: Optional[str] = None) -> None:
        """Clear conversation history."""
        with self._connect() as conn:
            cursor = conn.cursor()
            if session_id:
                cursor.execute("DELETE FROM conversations WHERE session_id = ?",
                              (session_id,))
            else:
                cursor.execute("DELETE FROM conversations")
            logger.info(f"Conversations cleared: {session_id or 'all'}")

    # ─── Memory Methods ──────────────────────────────────────────────────────

    def save_memory(self, key: str, value: str, category: str = "general",
                    importance: int = 1, ttl_days: Optional[int] = None) -> None:
        """Save or update a memory."""
        with self._connect() as conn:
            cursor = conn.cursor()
            expires_at = None
            if ttl_days:
                expires_at = (datetime.now() + timedelta(days=ttl_days)).isoformat()

            cursor.execute("""
                INSERT INTO memories (key, value, category, importance, expires_at, updated_at)
                VALUES (?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
                ON CONFLICT(key) DO UPDATE SET
                    value = excluded.value,
                    category = excluded.category,
                    importance = excluded.importance,
                    expires_at = excluded.expires_at,
                    updated_at = CURRENT_TIMESTAMP
            """, (key, value, category, importance, expires_at))
            logger.debug(f"Memory saved: {key}")

    def get_memory(self, key: str) -> Optional[str]:
        """Retrieve a memory by key."""
        with self._connect() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT value FROM memories WHERE key = ? AND "
                "(expires_at IS NULL OR expires_at > datetime('now'))",
                (key,)
            )
            row = cursor.fetchone()
            return row["value"] if row else None

    def search_memories(self, query: str, category: Optional[str] = None,
                        limit: int = 10) -> List[Dict[str, Any]]:
        """Search memories by key or value."""
        with self._connect() as conn:
            cursor = conn.cursor()
            sql = "SELECT * FROM memories WHERE (key LIKE ? OR value LIKE ?)"
            params = [f"%{query}%", f"%{query}%"]

            if category:
                sql += " AND category = ?"
                params.append(category)

            sql += " ORDER BY importance DESC, updated_at DESC LIMIT ?"
            params.append(limit)

            cursor.execute(sql, params)
            return [dict(row) for row in cursor.fetchall()]

    def delete_memory(self, key: str) -> bool:
        """Delete a memory by key."""
        with self._connect() as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM memories WHERE key = ?", (key,))
            deleted = cursor.rowcount > 0
            if deleted:
                logger.info(f"Memory deleted: {key}")
            return deleted

    # ─── Notes Methods ───────────────────────────────────────────────────────

    def add_note(self, title: str, content: str, tags: str = "") -> int:
        """Add a new note."""
        with self._connect() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "INSERT INTO notes (title, content, tags) VALUES (?, ?, ?)",
                (title, content, tags)
            )
            logger.info(f"Note added: {title}")
            return cursor.lastrowid

    def get_notes(self, search: Optional[str] = None,
                  pinned_only: bool = False) -> List[Dict[str, Any]]:
        """Retrieve notes with optional search."""
        with self._connect() as conn:
            cursor = conn.cursor()
            sql = "SELECT * FROM notes WHERE 1=1"
            params = []

            if search:
                sql += " AND (title LIKE ? OR content LIKE ? OR tags LIKE ?)"
                params.extend([f"%{search}%"] * 3)

            if pinned_only:
                sql += " AND pinned = 1"

            sql += " ORDER BY pinned DESC, updated_at DESC"
            cursor.execute(sql, params)
            return [dict(row) for row in cursor.fetchall()]

    def update_note(self, note_id: int, title: str = None,
                   content: str = None, tags: str = None,
                   pinned: bool = None) -> bool:
        """Update a note."""
        with self._connect() as conn:
            cursor = conn.cursor()
            updates = []
            params = []
            if title is not None:
                updates.append("title = ?")
                params.append(title)
            if content is not None:
                updates.append("content = ?")
                params.append(content)
            if tags is not None:
                updates.append("tags = ?")
                params.append(tags)
            if pinned is not None:
                updates.append("pinned = ?")
                params.append(1 if pinned else 0)

            if not updates:
                return False

            updates.append("updated_at = CURRENT_TIMESTAMP")
            params.append(note_id)
            cursor.execute(
                f"UPDATE notes SET {', '.join(updates)} WHERE id = ?",
                params
            )
            return cursor.rowcount > 0

    def delete_note(self, note_id: int) -> bool:
        """Delete a note."""
        with self._connect() as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM notes WHERE id = ?", (note_id,))
            return cursor.rowcount > 0

    # ─── Todo Methods ────────────────────────────────────────────────────────

    def add_todo(self, title: str, description: str = "",
                 priority: int = 1, due_date: Optional[str] = None) -> int:
        """Add a new todo item."""
        with self._connect() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "INSERT INTO todos (title, description, priority, due_date) "
                "VALUES (?, ?, ?, ?)",
                (title, description, priority, due_date)
            )
            logger.info(f"Todo added: {title}")
            return cursor.lastrowid

    def get_todos(self, include_completed: bool = False) -> List[Dict[str, Any]]:
        """Retrieve todo items."""
        with self._connect() as conn:
            cursor = conn.cursor()
            sql = "SELECT * FROM todos"
            if not include_completed:
                sql += " WHERE completed = 0"
            sql += " ORDER BY priority DESC, due_date ASC, created_at DESC"
            cursor.execute(sql)
            return [dict(row) for row in cursor.fetchall()]

    def toggle_todo(self, todo_id: int) -> bool:
        """Toggle todo completion status."""
        with self._connect() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "UPDATE todos SET completed = CASE WHEN completed THEN 0 ELSE 1 END, "
                "completed_at = CASE WHEN completed THEN NULL ELSE CURRENT_TIMESTAMP END "
                "WHERE id = ?", (todo_id,)
            )
            return cursor.rowcount > 0

    def delete_todo(self, todo_id: int) -> bool:
        """Delete a todo item."""
        with self._connect() as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM todos WHERE id = ?", (todo_id,))
            return cursor.rowcount > 0

    # ─── Reminder Methods ────────────────────────────────────────────────────

    def add_reminder(self, title: str, message: str, reminder_time: str,
                     repeat: str = "once") -> int:
        """Add a new reminder."""
        with self._connect() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "INSERT INTO reminders (title, message, reminder_time, repeat_interval) "
                "VALUES (?, ?, ?, ?)",
                (title, message, reminder_time, repeat)
            )
            logger.info(f"Reminder set: {title} at {reminder_time}")
            return cursor.lastrowid

    def get_due_reminders(self) -> List[Dict[str, Any]]:
        """Get reminders that are due."""
        with self._connect() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT * FROM reminders WHERE is_active = 1 "
                "AND reminder_time <= datetime('now', 'localtime')"
            )
            return [dict(row) for row in cursor.fetchall()]

    def snooze_reminder(self, reminder_id: int, minutes: int = 5) -> bool:
        """Snooze a reminder."""
        with self._connect() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "UPDATE reminders SET reminder_time = datetime('now', "
                f"'+{minutes} minutes') WHERE id = ?",
                (reminder_id,)
            )
            return cursor.rowcount > 0

    def dismiss_reminder(self, reminder_id: int) -> bool:
        """Dismiss a reminder."""
        with self._connect() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "UPDATE reminders SET is_active = 0 WHERE id = ?",
                (reminder_id,)
            )
            return cursor.rowcount > 0

    # ─── Alarm Methods ───────────────────────────────────────────────────────

    def add_alarm(self, label: str, time: str, days: Optional[List[int]] = None) -> int:
        """Add a new alarm."""
        with self._connect() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "INSERT INTO alarms (label, time, days) VALUES (?, ?, ?)",
                (label, time, json.dumps(days or []))
            )
            logger.info(f"Alarm set: {label} at {time}")
            return cursor.lastrowid

    def get_active_alarms(self) -> List[Dict[str, Any]]:
        """Get all active alarms."""
        with self._connect() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM alarms WHERE is_active = 1")
            return [dict(row) for row in cursor.fetchall()]

    # ─── Logging Methods ─────────────────────────────────────────────────────

    def log_automation(self, command: str, action: str, status: str = "success",
                       result: str = "") -> None:
        """Log an automation action."""
        with self._connect() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "INSERT INTO automation_log (command, action, status, result) "
                "VALUES (?, ?, ?, ?)",
                (command, action, status, result)
            )

    # ─── Preferences Methods ─────────────────────────────────────────────────

    def get_preference(self, key: str, default: Any = None) -> Any:
        """Get a user preference."""
        with self._connect() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT value FROM preferences WHERE key = ?", (key,))
            row = cursor.fetchone()
            if row:
                try:
                    return json.loads(row["value"])
                except (json.JSONDecodeError, TypeError):
                    return row["value"]
            return default

    def set_preference(self, key: str, value: Any) -> None:
        """Set a user preference."""
        with self._connect() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO preferences (key, value, updated_at)
                VALUES (?, ?, CURRENT_TIMESTAMP)
                ON CONFLICT(key) DO UPDATE SET
                    value = excluded.value,
                    updated_at = CURRENT_TIMESTAMP
            """, (key, json.dumps(value) if not isinstance(value, str) else value))

    # ─── Utility ─────────────────────────────────────────────────────────────

    def get_stats(self) -> Dict[str, int]:
        """Get database statistics."""
        with self._connect() as conn:
            cursor = conn.cursor()
            stats = {}
            tables = ["conversations", "memories", "notes", "todos",
                      "reminders", "alarms", "automation_log"]
            for table in tables:
                cursor.execute(f"SELECT COUNT(*) as count FROM {table}")
                row = cursor.fetchone()
                stats[table] = row["count"]
            return stats

    def vacuum(self) -> None:
        """Optimize database storage."""
        with self._connect() as conn:
            conn.execute("VACUUM")
            logger.info("Database vacuumed.")

    def close(self) -> None:
        """Close database (placeholder for cleanup)."""
        logger.info("Database connection closed.")


# ─── Global Database Instance ────────────────────────────────────────────────
db = Database()

