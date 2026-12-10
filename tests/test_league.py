
import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture
def client(tmp_path, monkeypatch):
    """Для каждого теста создаётся отдельная временная база."""
    database_path = tmp_path / "test_league.db"
    monkeypatch.setenv("DATABASE_PATH", str(database_path))

    with TestClient(app) as test_client:
        yield test_client


def create_team(client, name):
    """Вспомогательная функция для создания команды."""
    response = client.post("/teams", json={"name": name})
    assert response.status_code == 201
    return response.json()


def test_health(client):
    response = client.get("/health/ready")

    assert response.status_code == 200
    assert response.json() == {"status": "ready"}


def test_create_and_list_teams(client):
    create_team(client, "Орлы")
    create_team(client, "Атлетик")

    response = client.get("/teams")

    assert response.status_code == 200
    assert len(response.json()) == 2


def test_duplicate_team_rejected(client):
    create_team(client, "Орлы")

    response = client.post("/teams", json={"name": "орлы"})

    assert response.status_code == 409


def test_empty_team_name_rejected(client):
    response = client.post("/teams", json={"name": "   "})

    assert response.status_code == 422


def test_full_tournament_calculation(client):
    """Проверка побед, ничьих, голов и турнирных очков."""
    orly = create_team(client, "Орлы")
    atletik = create_team(client, "Атлетик")
    torpedo = create_team(client, "Торпедо")

    matches = [
        {
            "home_team_id": orly["id"],
            "away_team_id": atletik["id"],
            "home_score": 2,
            "away_score": 1,
        },
        {
            "home_team_id": torpedo["id"],
            "away_team_id": orly["id"],
            "home_score": 1,
            "away_score": 1,
        },
        {
            "home_team_id": atletik["id"],
            "away_team_id": torpedo["id"],
            "home_score": 3,
            "away_score": 0,
        },
    ]

    for match in matches:
        response = client.post("/matches", json=match)
        assert response.status_code == 201

    response = client.get("/standings")

    assert response.status_code == 200

    standings = response.json()

    assert [team["team_name"] for team in standings] == [
        "Орлы",
        "Атлетик",
        "Торпедо",
    ]

    assert [team["points"] for team in standings] == [4, 3, 1]

    assert [team["played"] for team in standings] == [2, 2, 2]

    assert [team["goal_difference"] for team in standings] == [
        1, 2, -3
    ]


def test_team_cannot_play_against_itself(client):
    team = create_team(client, "Орлы")

    response = client.post(
        "/matches",
        json={
            "home_team_id": team["id"],
            "away_team_id": team["id"],
            "home_score": 2,
            "away_score": 1,
        },
    )

    assert response.status_code == 400


def test_unknown_team_rejected(client):
    team = create_team(client, "Орлы")

    response = client.post(
        "/matches",
        json={
            "home_team_id": team["id"],
            "away_team_id": 999,
            "home_score": 1,
            "away_score": 0,
        },
    )

    assert response.status_code == 404


def test_negative_score_rejected(client):
    orly = create_team(client, "Орлы")
    atletik = create_team(client, "Атлетик")

    response = client.post(
        "/matches",
        json={
            "home_team_id": orly["id"],
            "away_team_id": atletik["id"],
            "home_score": -1,
            "away_score": 0,
        },
    )

    assert response.status_code == 422


def test_team_with_matches_cannot_be_deleted(client):
    orly = create_team(client, "Орлы")
    atletik = create_team(client, "Атлетик")

    client.post(
        "/matches",
        json={
            "home_team_id": orly["id"],
            "away_team_id": atletik["id"],
            "home_score": 2,
            "away_score": 1,
        },
    )

    response = client.delete(f"/teams/{orly['id']}")

    assert response.status_code == 409


def test_delete_match_updates_standings(client):
    orly = create_team(client, "Орлы")
    atletik = create_team(client, "Атлетик")

    match = client.post(
        "/matches",
        json={
            "home_team_id": orly["id"],
            "away_team_id": atletik["id"],
            "home_score": 2,
            "away_score": 1,
        },
    )

    match_id = match.json()["id"]

    response = client.delete(f"/matches/{match_id}")

    assert response.status_code == 200

    standings = client.get("/standings").json()

    assert all(team["played"] == 0 for team in standings)
    assert all(team["points"] == 0 for team in standings)

