from datetime import datetime
from uuid import UUID
from fastapi import Depends, FastAPI, HTTPException, status
from pydantic import BaseModel, Field
from FocusSession import MilestoneService, Milestone, MilestoneRepo
from storageSQL import SqlModelMilestoneRepo

class MilestoneCreate(BaseModel):
    name: str = Field(min_length=1,max_length=120)
    weekly_target_time_mins: int=Field(gt=0)

class SessionCreate(BaseModel):
    minutes: int = Field(gt=0)
    note: str=""

class SessionRead(BaseModel):
    minutes: int
    note: str
    recorded_at: datetime

class MilestoneRead(BaseModel):
    id: UUID
    name: str
    weekly_target_time_mins: int
    total_minutes: int
    completion_percent: float
    sessions: list[SessionRead]

class ProgressRead(BaseModel):
    milestone_id: UUID
    total_minutes: int
    weekly_target_time_mins: int
    completion_percent: float

_repo = SqlModelMilestoneRepo("sqlite:///milestones.db")

def get_service() -> MilestoneService:
    return MilestoneService(_repo)

def _to_milestone_read(milestone) -> MilestoneRead:
    return MilestoneRead(id=milestone.id, name=milestone.name,weekly_target_time_mins=milestone.weekly_target_time_mins,
        total_minutes=milestone.total_minutes(),completion_percent=milestone.completion_percent(),
        sessions=[SessionRead(minutes=s.minutes, note=s.note,recorded_at=s.recorded_at, )for s in milestone.sessions])

app = FastAPI(title="milestone API")

@app.post("/milestones", response_model=MilestoneRead, status_code=status.HTTP_201_CREATED)
def create_milestone(payload: MilestoneCreate, service: MilestoneService = Depends(get_service())) -> MilestoneRead:
    try:
        milestone = service.create_milestone(name=payload.name, weekly_target_time_mins=payload.weekly_target_time_mins)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST)
    return _to_milestone_read(milestone)

@app.get("/milestones", response_model=list[MilestoneRead])
def list_milestones(service: MilestoneService = Depends(get_service())) -> list[MilestoneRead]:
    milestones = service._repo.list_all()
    return [_to_milestone_read(m) for m in milestones]

@app.get("/milestones/{milestone_id}", response_model=MilestoneRead)
def get_milestone(milestone_id: UUID, service: MilestoneService = Depends(get_service())) -> MilestoneRead:
    milestone = service._repo.get(milestone_id)
    if milestone is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND)
    return _to_milestone_read(milestone)

@app.post("/milestones/{milestone_id}/sessions", response_model=SessionRead,status_code=status.HTTP_201_CREATED)
def log_session(milestone_id:UUID,payload:SessionCreate,service:MilestoneService=Depends(get_service))->SessionRead:
    try:
        session = service.log_session(milestone_id=milestone_id,minutes=payload.minutes,note=payload.note)
    except KeyError as ex:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND)
    except ValueError as ex:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST)
    return SessionRead(minutes=session.minutes,note=session.note,recorded_at=session.recorded_at)

@app.get("/milestones/{milestone_id}/progress", response_model=ProgressRead)
def get_progress(milestone_id:UUID,service:MilestoneService=Depends(get_service)) -> ProgressRead:
    milestone = service._repo.get(milestone_id)
    if milestone is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND)
    return ProgressRead(milestone_id=milestone.id,total_minutes=milestone.total_minutes(),
                        weekly_target_time_mins=milestone.weekly_target_time_mins,completion_percent=milestone.completion_percent())
