
import sqlite3
from contextlib import asynccontextmanager
from datetime import datetime, timezone

from fastapi import FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware

from app.database import get_connection, init_db
from app.models import (
    TeamCreate,
    TeamOut,
    MatchCreate,
    MatchOut,
    StandingOut,
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Инициализация базы данных при запуске сервера."""
    init_db()
    yield


app = FastAPI(
    title="Amateur League API",
    description="API для управления любительской футбольной лигой.",
    version="1.0.0",
    lifespan=lifespan,
)

# Разрешаем подключение будущего frontend из GitHub Pages.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
def root():
    return {
        "message": "Amateur League API",
        "version": "1.0.0",
        "documentation": "/docs",
    }


@app.get("/health")
@app.get("/health/ready")
def health():
    return {"status": "ready"}


# -------------------- TEAMS --------------------


@app.get("/teams", response_model=list[TeamOut])
def get_teams():
    """Получение списка всех команд."""
    with get_connection() as connection:
        rows = connection.execute(
            "SELECT id, name FROM teams ORDER BY name COLLATE NOCASE"
        ).fetchall()

    return [dict(row) for row in rows]


@app.post(
    "/teams",
    response_model=TeamOut,
    status_code=status.HTTP_201_CREATED,
)
def create_team(team: TeamCreate):
    """Добавление новой команды с проверкой дубликатов."""
    try:
        with get_connection() as connection:
            existing_names = connection.execute(
                "SELECT name FROM teams"
            ).fetchall()

            # casefold() корректно сравнивает русские буквы
            # без учёта регистра.
            if any(
                row["name"].casefold() == team.name.casefold()
                for row in existing_names
            ):
                raise HTTPException(
                    status_code=409,
                    detail="Команда с таким названием уже существует",
                )

            cursor = connection.execute(
                "INSERT INTO teams (name) VALUES (?)",
                (team.name,),
            )

            row = connection.execute(
                "SELECT id, name FROM teams WHERE id = ?",
                (cursor.lastrowid,),
            ).fetchone()

        return dict(row)

    except sqlite3.IntegrityError:
        raise HTTPException(
            status_code=409,
            detail="Команда с таким названием уже существует",
        )


@app.delete("/teams/{team_id}")
def delete_team(team_id: int):
    """Удаление команды, если она не участвует в матчах."""
    try:
        with get_connection() as connection:
            cursor = connection.execute(
                "DELETE FROM teams WHERE id = ?",
                (team_id,),
            )

            if cursor.rowcount == 0:
                raise HTTPException(
                    status_code=404,
                    detail="Команда не найдена",
                )

    except sqlite3.IntegrityError:
        raise HTTPException(
            status_code=409,
            detail="Нельзя удалить команду, участвующую в матчах",
        )

    return {"message": "Команда удалена"}


# -------------------- MATCHES --------------------


@app.get("/matches", response_model=list[MatchOut])
def get_matches():
    """Получение списка матчей."""
    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT
                m.id,
                m.home_team_id,
                m.away_team_id,
                home.name AS home_team_name,
                away.name AS away_team_name,
                m.home_score,
                m.away_score,
                m.played_at
            FROM matches AS m
            JOIN teams AS home ON home.id = m.home_team_id
            JOIN teams AS away ON away.id = m.away_team_id
            ORDER BY m.played_at DESC, m.id DESC
            """
        ).fetchall()

    return [dict(row) for row in rows]


@app.post(
    "/matches",
    response_model=MatchOut,
    status_code=status.HTTP_201_CREATED,
)
def create_match(match: MatchCreate):
    """Регистрация результата матча."""

    if match.home_team_id == match.away_team_id:
        raise HTTPException(
            status_code=400,
            detail="Команда не может играть сама с собой",
        )

    played_at = match.played_at or datetime.now(timezone.utc)

    try:
        with get_connection() as connection:
            teams = connection.execute(
                "SELECT id FROM teams WHERE id IN (?, ?)",
                (match.home_team_id, match.away_team_id),
            ).fetchall()

            if len(teams) != 2:
                raise HTTPException(
                    status_code=404,
                    detail="Одна или обе команды не найдены",
                )

            cursor = connection.execute(
                """
                INSERT INTO matches (
                    home_team_id,
                    away_team_id,
                    home_score,
                    away_score,
                    played_at
                )
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    match.home_team_id,
                    match.away_team_id,
                    match.home_score,
                    match.away_score,
                    played_at.isoformat(),
                ),
            )

            row = connection.execute(
                """
                SELECT
                    m.id,
                    m.home_team_id,
                    m.away_team_id,
                    home.name AS home_team_name,
                    away.name AS away_team_name,
                    m.home_score,
                    m.away_score,
                    m.played_at
                FROM matches AS m
                JOIN teams AS home ON home.id = m.home_team_id
                JOIN teams AS away ON away.id = m.away_team_id
                WHERE m.id = ?
                """,
                (cursor.lastrowid,),
            ).fetchone()

        return dict(row)

    except sqlite3.IntegrityError:
        raise HTTPException(
            status_code=400,
            detail="Не удалось сохранить результат матча",
        )


@app.delete("/matches/{match_id}")
def delete_match(match_id: int):
    """Удаление результата матча."""
    with get_connection() as connection:
        cursor = connection.execute(
            "DELETE FROM matches WHERE id = ?",
            (match_id,),
        )

        if cursor.rowcount == 0:
            raise HTTPException(
                status_code=404,
                detail="Матч не найден",
            )

    return {"message": "Матч удалён"}


# -------------------- STANDINGS --------------------


@app.get("/standings", response_model=list[StandingOut])
def get_standings():
    """Расчёт и получение турнирной таблицы."""

    with get_connection() as connection:
        teams = connection.execute(
            "SELECT id, name FROM teams"
        ).fetchall()

        matches = connection.execute(
            """
            SELECT
                home_team_id,
                away_team_id,
                home_score,
                away_score
            FROM matches
            """
        ).fetchall()

    statistics = {}

    for team in teams:
        statistics[team["id"]] = {
            "team_id": team["id"],
            "team_name": team["name"],
            "played": 0,
            "wins": 0,
            "draws": 0,
            "losses": 0,
            "goals_for": 0,
            "goals_against": 0,
            "goal_difference": 0,
            "points": 0,
        }

    for match in matches:
        home_id = match["home_team_id"]
        away_id = match["away_team_id"]

        home_score = match["home_score"]
        away_score = match["away_score"]

        home = statistics[home_id]
        away = statistics[away_id]

        home["played"] += 1
        away["played"] += 1

        home["goals_for"] += home_score
        home["goals_against"] += away_score

        away["goals_for"] += away_score
        away["goals_against"] += home_score

        if home_score > away_score:
            home["wins"] += 1
            home["points"] += 3
            away["losses"] += 1

        elif home_score < away_score:
            away["wins"] += 1
            away["points"] += 3
            home["losses"] += 1

        else:
            home["draws"] += 1
            away["draws"] += 1
            home["points"] += 1
            away["points"] += 1

    result = list(statistics.values())

    for team in result:
        team["goal_difference"] = (
            team["goals_for"] - team["goals_against"]
        )

    # Сортировка: очки, разница мячей, забитые мячи, название.
    result.sort(
        key=lambda team: (
            -team["points"],
            -team["goal_difference"],
            -team["goals_for"],
            team["team_name"].casefold(),
        )
    )

    for position, team in enumerate(result, start=1):
        team["position"] = position

    return result

