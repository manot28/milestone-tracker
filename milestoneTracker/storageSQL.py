from datetime import datetime, timezone
from uuid import UUID

from sqlmodel import Field, Relationship, Session as DbSession, SQLModel, create_engine, select
from FocusSession import Milestone, MilestoneRepo, MilestoneService, Session, WeeklyTargetPolicy

class MilestoneRow(SQLModel, table=True):
    __tablename__ = "milestones"
    id: str = Field(primary_key=True)
    name: str
    weekly_target_time_mins: int
    sessions: list["SessionRow"] = Relationship(back_populates="milestone", sa_relationship_kwargs={"cascade": "all, delete-orphan"})

class SessionRow(SQLModel, table=True):
    __tablename__ = "focus_session"
    id: int | None = Field(default=None, primary_key=True)
    milestone_id: str = Field(foreign_key="milestones.id", index=True)
    minutes: int
    note: str=""
    recorded_at: datetime = Field(default_factory=lambda: datetime.now((timezone.utc)))
    milestone: MilestoneRow | None = Relationship(back_populates="sessions")

class SqlModelMilestoneRepo:
    def __init__(self, db_url: str="sqlite:///milestones.db") -> None:
        connect_args = {"check_same_thread": False} if db_url.startswith("sqlite") else {}
        self.engine = create_engine(db_url, connect_args=connect_args)
        SQLModel.metadata.create_all(self.engine)

    def save(self, milestone: Milestone) -> None:
        milestone_id_str = str(milestone.id)
        with DbSession(self.engine) as db:
            row = db.get(MilestoneRow, milestone_id_str)
            if row is None:
                row = MilestoneRow(id=milestone_id_str, name=milestone.name, weekly_target_time_mins = milestone.weekly_target_time_mins)
                db.add(row)
            else:
                row.name = milestone.name
                row.weekly_target_time_mins = milestone.weekly_target_time_mins

            row.sessions.clear()
            for s in milestone.sessions:
                row.sessions.append(SessionRow(milestone_id=milestone_id_str,minutes=s.minutes,note=s.note,recorded_at=s.recorded_at))
            db.commit()

    def get(self, milestone_id: UUID) -> Milestone | None:
        with DbSession(self.engine) as db:
            row = db.get(MilestoneRow, str(milestone_id))
            if row is None:
                return None
            return self._to_domain(row)

    def list_all(self) -> list[Milestone]:
        with DbSession(self.engine) as db:
            rows = db.exec(select(MilestoneRow)).all()
            return [self._to_domain(r) for r in rows]

    @staticmethod
    def _to_domain(row: MilestoneRow) -> Milestone:
        sessions = [Session(minutes=s.minutes,note=s.note,recorded_at=s.recorded_at)for s in row.sessions]
        return Milestone(name=row.name,weekly_target_time_mins=row.weekly_target_time_mins,id=UUID(row.id),sessions=sessions)


repo = SqlModelMilestoneRepo("sqlite:///milestones.db")
service = MilestoneService(repo)

m = service.create_milestone("FastAPI", 120)
service.log_session(m.id, 30, "read docs")

# Re-open from DB to prove persistence across restarts:
reloaded = repo.get(m.id)
print(reloaded.total_minutes(), reloaded.completion_percent())

