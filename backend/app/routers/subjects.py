from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session, selectinload

from app.database import get_db
from app.deps import get_current_user
from app.models import Subject, Unit, User, UserSubjectEnrollment
from app.schemas import EnrollmentOut, EnrollRequest, SubjectOut, SubjectSummaryOut

router = APIRouter(prefix="/subjects", tags=["subjects"])


@router.get("", response_model=list[SubjectSummaryOut])
def list_subjects(db: Session = Depends(get_db)):
    """Lightweight list for the subject-picker screen (no units payload)."""
    rows = (
        db.query(Subject, func.count(Unit.id).label("unit_count"))
        .outerjoin(Unit, Unit.subject_id == Subject.id)
        .group_by(Subject.id)
        .order_by(Subject.order_index)
        .all()
    )
    return [
        SubjectSummaryOut(
            id=s.id,
            key=s.key,
            name=s.name,
            order_index=s.order_index,
            weightage_percent=float(s.weightage_percent) if s.weightage_percent is not None else None,
            unit_count=count,
        )
        for s, count in rows
    ]


@router.get("/{subject_id}", response_model=SubjectOut)
def get_subject(subject_id: int, db: Session = Depends(get_db)):
    """Full detail for a subject's skill-tree screen, including its units."""
    subject = (
        db.query(Subject)
        .options(selectinload(Subject.units))
        .filter(Subject.id == subject_id)
        .first()
    )
    if subject is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Subject not found")
    return subject


@router.post("/enroll", response_model=EnrollmentOut, status_code=status.HTTP_201_CREATED)
def enroll(
    payload: EnrollRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    subject = db.get(Subject, payload.subject_id)
    if subject is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Subject not found")

    existing = (
        db.query(UserSubjectEnrollment)
        .filter(
            UserSubjectEnrollment.user_id == current_user.id,
            UserSubjectEnrollment.subject_id == payload.subject_id,
        )
        .first()
    )
    if existing:
        return existing

    first_unit = (
        db.query(Unit)
        .filter(Unit.subject_id == payload.subject_id)
        .order_by(Unit.order_index)
        .first()
    )

    enrollment = UserSubjectEnrollment(
        user_id=current_user.id,
        subject_id=payload.subject_id,
        current_unit_id=first_unit.id if first_unit else None,
    )
    db.add(enrollment)
    db.commit()
    db.refresh(enrollment)
    return enrollment


@router.get("/me/enrollments", response_model=list[EnrollmentOut])
def my_enrollments(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Drives the 'resume where you left off' home screen across all enrolled subjects."""
    return (
        db.query(UserSubjectEnrollment)
        .filter(UserSubjectEnrollment.user_id == current_user.id)
        .all()
    )
