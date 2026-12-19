from dataclasses import dataclass, field

from datetime import datetime, timezone

from typing import Protocol

from uuid import UUID, uuid4


@dataclass
class Session:
    minutes: int

    note: str = ""

    recorded_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def __post_init__(self) -> None:
        if self.minutes <= 0:
            raise ValueError("session time must be > 0")


class ProgressPolicy(Protocol):

    def calculate(self, total_mins: int, weekly_target_mins: int) -> float: ...


@dataclass
class WeeklyTargetPolicy:

    def calculate(self, total_mins: int, weekly_target_mins: int) -> float:
        if weekly_target_mins <= 0:
            return 0

        return round((total_mins / weekly_target_mins) * 100, 1)


@dataclass
class Milestone:
    name: str

    weekly_target_time_mins: int

    id: UUID = field(default_factory=uuid4)

    sessions: list[Session] = field(default_factory=list)

    policy: ProgressPolicy = field(default_factory=WeeklyTargetPolicy)

    def add_session(self, minutes: int, note: str = "") -> Session:
        session = Session(minutes, note)

        self.sessions.append(session)

        return session

    def total_minutes(self) -> int:
        return sum(s.minutes for s in self.sessions)

    def completion_percent(self) -> float:
        return self.policy.calculate(total_mins=self.total_minutes(), weekly_target_mins=self.weekly_target_time_mins, )


class MilestoneRepo(Protocol):

    def save(self, milestone: Milestone) -> None: ...

    def get(self, milestone_id: UUID) -> Milestone | None: ...

    def list_all(self) -> list[Milestone]: ...


class InMemoryMilestoneRepo:

    def __init__(self) -> None:
        self._items: dict[UUID, Milestone] = {}

    def save(self, milestone: Milestone) -> None:
        self._items[milestone.id] = milestone

    def get(self, milestone_id: UUID) -> Milestone | None:
        return self._items.get(milestone_id)

    def list_all(self) -> list[Milestone]:
        return list(self._items.values())


class MilestoneService:

    def __init__(self, repo: MilestoneRepo) -> None:
        self._repo = repo

    def create_milestone(self, name: str, weekly_target_time_mins: int) -> Milestone:
        milestone = Milestone(name=name, weekly_target_time_mins=weekly_target_time_mins)

        self._repo.save(milestone)

        return milestone

    def log_session(self, milestone_id: UUID, minutes: int, note: str = "") -> Session:
        milestone = self._repo.get(milestone_id)

        if milestone is None:
            raise KeyError(f"milestone {milestone_id} not found =(")

        session = milestone.add_session(minutes=minutes, note=note)

        self._repo.save(milestone)

        return session


repo = InMemoryMilestoneRepo()

service = MilestoneService(repo)

m = service.create_milestone("FastAPI", 120)

service.log_session(m.id, 30, "read docs")

print(m.total_minutes(), m.completion_percent())