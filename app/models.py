from datetime import datetime

from pydantic import BaseModel, Field, field_validator


class TeamCreate(BaseModel):
    name: str = Field(min_length=1, max_length=50)

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        value = " ".join(value.split())

        if not value:
            raise ValueError("Название команды не может быть пустым")

        return value


class TeamOut(BaseModel):
    id: int
    name: str


class MatchCreate(BaseModel):
    home_team_id: int = Field(gt=0)
    away_team_id: int = Field(gt=0)
    home_score: int = Field(ge=0, le=99)
    away_score: int = Field(ge=0, le=99)
    played_at: datetime | None = None


class MatchOut(BaseModel):
    id: int
    home_team_id: int
    away_team_id: int
    home_team_name: str
    away_team_name: str
    home_score: int
    away_score: int
    played_at: str


class StandingOut(BaseModel):
    position: int
    team_id: int
    team_name: str
    played: int
    wins: int
    draws: int
    losses: int
    goals_for: int
    goals_against: int
    goal_difference: int
    points: int
