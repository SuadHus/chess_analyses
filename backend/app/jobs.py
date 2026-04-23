"""In-memory job registry for analysis SSE streams."""
from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from typing import Literal, Optional

from nanoid import generate as nano_generate

JobStatus = Literal["queued", "running", "done", "error", "cancelled"]


@dataclass
class Job:
    id: str
    status: JobStatus = "queued"
    events: asyncio.Queue = field(default_factory=asyncio.Queue)
    result_game_id: Optional[str] = None
    error: Optional[str] = None
    task: Optional[asyncio.Task] = None

    async def publish(self, event: dict) -> None:
        await self.events.put(event)

    async def close(self) -> None:
        """Signal the SSE subscriber that the stream is complete."""
        await self.events.put(None)


class JobRegistry:
    def __init__(self) -> None:
        self._jobs: dict[str, Job] = {}

    def create(self) -> Job:
        job_id = nano_generate(size=12)
        job = Job(id=job_id)
        self._jobs[job_id] = job
        return job

    def get(self, job_id: str) -> Optional[Job]:
        return self._jobs.get(job_id)

    def remove(self, job_id: str) -> None:
        self._jobs.pop(job_id, None)
