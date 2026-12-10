import os
import sqlite3

from contextlib import contextmanager
from pathlib import Path
from typing import Iterator


DEFAULT_DATABASE_PATH = (
    Path(__file__).resolve().parent.parent / "data" / "league.db"
)


def get_database_path() -> Path:
    """Возвращает путь к файлу SQLite."""
    return Path(os.getenv("DATABASE_PATH", str(DEFAULT_DATABASE_PATH)))


@contextmanager
def get_connection() -> Iterator[sqlite3.Connection]:
    """Создаёт подключение к базе данных и закрывает его после работы."""
    database_path = get_database_path()
    database_path.parent.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(database_path, timeout=10)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")

    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def init_db() -> None:
    """Создаёт таблицы команд и матчей, если их ещё нет."""
    with get_connection() as connection:
        connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS teams (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL COLLATE NOCASE UNIQUE,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS matches (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                home_team_id INTEGER NOT NULL,
                away_team_id INTEGER NOT NULL,
                home_score INTEGER NOT NULL CHECK(home_score >= 0),
                away_score INTEGER NOT NULL CHECK(away_score >= 0),
                played_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,

                FOREIGN KEY(home_team_id)
                    REFERENCES teams(id) ON DELETE RESTRICT,

                FOREIGN KEY(away_team_id)
                    REFERENCES teams(id) ON DELETE RESTRICT,

                CHECK(home_team_id <> away_team_id)
            );

            CREATE INDEX IF NOT EXISTS idx_matches_home_team
                ON matches(home_team_id);

            CREATE INDEX IF NOT EXISTS idx_matches_away_team
                ON matches(away_team_id);
            """
        )
