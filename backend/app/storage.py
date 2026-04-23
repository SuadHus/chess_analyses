"""SQLite-backed storage for analyzed games."""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Optional

from sqlmodel import Field, SQLModel, Session, create_engine, select


class Game(SQLModel, table=True):
    __tablename__ = "games"

    id: str = Field(primary_key=True)
    pgn_hash: str = Field(index=True, unique=True)
    source_url: Optional[str] = None
    pgn: str
    white: Optional[str] = None
    black: Optional[str] = None
    white_rating: Optional[int] = None
    black_rating: Optional[int] = None
    result: Optional[str] = None
    time_control: Optional[str] = None
    eco: Optional[str] = None
    opening_name: Optional[str] = None
    depth: int
    accuracy_white: Optional[float] = None
    accuracy_black: Optional[float] = None
    analysis_json: str
    created_at: datetime = Field(default_factory=datetime.utcnow, index=True)


class Storage:
    def __init__(self, db_path: Path) -> None:
        db_path.parent.mkdir(parents=True, exist_ok=True)
        # check_same_thread=False so FastAPI threadpool can use the same engine.
        self._engine = create_engine(
            f"sqlite:///{db_path}",
            connect_args={"check_same_thread": False},
        )
        SQLModel.metadata.create_all(self._engine)

    def find_by_hash(self, pgn_hash: str) -> Optional[Game]:
        with Session(self._engine) as s:
            return s.exec(select(Game).where(Game.pgn_hash == pgn_hash)).first()

    def get(self, game_id: str) -> Optional[Game]:
        with Session(self._engine) as s:
            return s.get(Game, game_id)

    def recent(self, limit: int = 20, offset: int = 0) -> list[Game]:
        with Session(self._engine) as s:
            return list(
                s.exec(
                    select(Game).order_by(Game.created_at.desc()).offset(offset).limit(limit)
                )
            )

    def save(self, game: Game) -> Game:
        with Session(self._engine) as s:
            s.add(game)
            s.commit()
            s.refresh(game)
            return game


def serialize_analysis(analysis: dict) -> str:
    return json.dumps(analysis, separators=(",", ":"), ensure_ascii=False)


def deserialize_analysis(blob: str) -> dict:
    return json.loads(blob)
