from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session, selectinload

from app.database import get_db
from app.deps import get_current_user
from app.models import Lesson, Question, Subject, Unit, User, UserAnswer, UserProgress, UserSubjectEnrollment, utcnow
from app.schemas import (
    LessonDetailOut,
    LessonListItemOut,
    LessonProgressOut,
    CheckAnswerRequest,
    QuestionPromptOut,
    QuestionResultOut,
    StartLessonResponse,
    SubmitLessonRequest,
    SubmitLessonResponse,
    SubjectLessonPlanOut,
    UnitLessonGroupOut,
)

router = APIRouter(tags=["lessons"])

_DIFFICULTY_ORDER = {"foundation": 0, "easy": 1, "medium": 2, "hard_pyq": 3}


def _sort_lessons(lessons: list[Lesson]) -> list[Lesson]:
    return sorted(lessons, key=lambda lesson: (_DIFFICULTY_ORDER.get(lesson.difficulty_tier, 99), lesson.order_index))


def _progress_map(db: Session, user_id: int, lesson_ids: list[int]) -> dict[int, UserProgress]:
    if not lesson_ids:
        return {}
    rows = (
        db.query(UserProgress)
        .filter(UserProgress.user_id == user_id, UserProgress.lesson_id.in_(lesson_ids))
        .all()
    )
    return {row.lesson_id: row for row in rows}


def _progress_out(progress: UserProgress | None) -> LessonProgressOut | None:
    if progress is None:
        return None
    return LessonProgressOut.model_validate(progress)


def _lesson_detail(lesson: Lesson) -> LessonDetailOut:
    unit = lesson.unit
    ordered_questions = sorted(lesson.questions, key=lambda question: question.order_index)
    return LessonDetailOut(
        id=lesson.id,
        unit_id=lesson.unit_id,
        title=lesson.title,
        difficulty_tier=lesson.difficulty_tier,
        order_index=lesson.order_index,
        question_count=lesson.question_count,
        unit_title=unit.title,
        unit_order_index=unit.order_index,
        questions=[QuestionPromptOut.model_validate(question) for question in ordered_questions],
    )


def _ensure_progress(db: Session, user_id: int, lesson: Lesson) -> UserProgress:
    progress = (
        db.query(UserProgress)
        .filter(UserProgress.user_id == user_id, UserProgress.lesson_id == lesson.id)
        .first()
    )
    if progress is None:
        progress = UserProgress(user_id=user_id, lesson_id=lesson.id, status="locked")
        db.add(progress)
        db.flush()
    return progress


def _advance_enrollment_if_needed(db: Session, user: User, lesson: Lesson) -> None:
    enrollment = (
        db.query(UserSubjectEnrollment)
        .filter(
            UserSubjectEnrollment.user_id == user.id,
            UserSubjectEnrollment.subject_id == lesson.unit.subject_id,
        )
        .first()
    )
    if enrollment is None:
        return

    unit = lesson.unit
    unit_lessons = db.query(Lesson).filter(Lesson.unit_id == unit.id).all()
    unit_progress = (
        db.query(UserProgress)
        .filter(
            UserProgress.user_id == user.id,
            UserProgress.lesson_id.in_([item.id for item in unit_lessons]),
        )
        .all()
    )
    if unit_lessons and len(unit_progress) == len(unit_lessons) and all(item.status == "completed" for item in unit_progress):
        next_unit = (
            db.query(Unit)
            .filter(Unit.subject_id == unit.subject_id, Unit.order_index > unit.order_index)
            .order_by(Unit.order_index)
            .first()
        )
        enrollment.current_unit_id = next_unit.id if next_unit else unit.id


@router.get("/subjects/{subject_id}/lessons", response_model=SubjectLessonPlanOut)
def subject_lessons(
    subject_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    subject = (
        db.query(Subject)
        .options(selectinload(Subject.units).selectinload(Unit.lessons))
        .filter(Subject.id == subject_id)
        .first()
    )
    if subject is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Subject not found")

    lesson_ids = [lesson.id for unit in subject.units for lesson in unit.lessons]
    progress_by_lesson = _progress_map(db, current_user.id, lesson_ids)

    return SubjectLessonPlanOut(
        id=subject.id,
        key=subject.key,
        name=subject.name,
        order_index=subject.order_index,
        weightage_percent=float(subject.weightage_percent) if subject.weightage_percent is not None else None,
        units=[
            UnitLessonGroupOut(
                id=unit.id,
                order_index=unit.order_index,
                title=unit.title,
                concept_notes=unit.concept_notes,
                lessons=[
                    LessonListItemOut(
                        id=lesson.id,
                        unit_id=lesson.unit_id,
                        title=lesson.title,
                        difficulty_tier=lesson.difficulty_tier,
                        order_index=lesson.order_index,
                        question_count=lesson.question_count,
                        progress=_progress_out(progress_by_lesson.get(lesson.id)),
                    )
                    for lesson in _sort_lessons(unit.lessons)
                ],
            )
            for unit in sorted(subject.units, key=lambda item: item.order_index)
        ],
    )


@router.get("/lessons/{lesson_id}", response_model=LessonDetailOut)
def lesson_detail(lesson_id: int, db: Session = Depends(get_db)):
    lesson = (
        db.query(Lesson)
        .options(selectinload(Lesson.unit), selectinload(Lesson.questions))
        .filter(Lesson.id == lesson_id)
        .first()
    )
    if lesson is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lesson not found")
    return _lesson_detail(lesson)


@router.post("/lessons/{lesson_id}/start", response_model=StartLessonResponse)
def start_lesson(
    lesson_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    lesson = (
        db.query(Lesson)
        .options(selectinload(Lesson.unit), selectinload(Lesson.questions))
        .filter(Lesson.id == lesson_id)
        .first()
    )
    if lesson is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lesson not found")

    progress = _ensure_progress(db, current_user.id, lesson)
    if progress.status == "locked":
        progress.status = "in_progress"
    db.commit()
    db.refresh(progress)

    return StartLessonResponse(lesson=_lesson_detail(lesson), progress=LessonProgressOut.model_validate(progress))


@router.post("/lessons/{lesson_id}/check", response_model=QuestionResultOut)
def check_answer(
    lesson_id: int,
    payload: CheckAnswerRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Validate one answer without completing the lesson.

    Keeping this separate from submission lets the client show Duolingo-style
    feedback while preserving the final lesson score and progress update.
    """
    question = (
        db.query(Question)
        .filter(Question.id == payload.question_id, Question.lesson_id == lesson_id)
        .first()
    )
    if question is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Question not found in this lesson")

    selected_answer = payload.selected_answer.strip()
    return QuestionResultOut(
        question_id=question.id,
        order_index=question.order_index,
        selected_answer=selected_answer,
        correct_answer=question.correct_answer,
        is_correct=selected_answer == question.correct_answer.strip(),
        explanation=question.explanation,
    )


@router.post("/lessons/{lesson_id}/submit", response_model=SubmitLessonResponse)
def submit_lesson(
    lesson_id: int,
    payload: SubmitLessonRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    lesson = (
        db.query(Lesson)
        .options(selectinload(Lesson.unit), selectinload(Lesson.questions))
        .filter(Lesson.id == lesson_id)
        .first()
    )
    if lesson is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lesson not found")

    if not lesson.questions:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Lesson has no questions yet")

    ordered_questions = sorted(lesson.questions, key=lambda question: question.order_index)
    seen_answers: dict[int, str] = {}
    for answer in payload.answers:
        seen_answers[answer.question_id] = answer.selected_answer

    results = []
    correct_count = 0
    for question in ordered_questions:
        selected_answer = seen_answers.get(question.id, "")
        is_correct = selected_answer.strip() == question.correct_answer.strip()
        if is_correct:
            correct_count += 1
        db.add(
            UserAnswer(
                user_id=current_user.id,
                question_id=question.id,
                selected_answer=selected_answer,
                is_correct=is_correct,
            )
        )
        results.append(
            {
                "question_id": question.id,
                "order_index": question.order_index,
                "selected_answer": selected_answer,
                "correct_answer": question.correct_answer,
                "is_correct": is_correct,
                "explanation": question.explanation,
            }
        )

    progress = _ensure_progress(db, current_user.id, lesson)
    progress.status = "completed"
    progress.score = correct_count
    progress.attempts = (progress.attempts or 0) + 1
    progress.last_attempted_at = utcnow()
    db.commit()
    db.refresh(progress)

    _advance_enrollment_if_needed(db, current_user, lesson)
    db.commit()

    return SubmitLessonResponse(
        lesson_id=lesson.id,
        score=correct_count,
        total_questions=len(ordered_questions),
        correct_count=correct_count,
        progress=LessonProgressOut.model_validate(progress),
        results=results,
    )
