from datetime import datetime

from pydantic import BaseModel, EmailStr, Field


# ---------------------------------------------------------------------------
# Auth
# ---------------------------------------------------------------------------
class SignupRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    name: str = Field(min_length=1, max_length=120)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class RefreshRequest(BaseModel):
    refresh_token: str


class LogoutRequest(BaseModel):
    refresh_token: str


class TokenPairResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


# ---------------------------------------------------------------------------
# User
# ---------------------------------------------------------------------------
class UserOut(BaseModel):
    id: int
    email: EmailStr
    name: str
    xp_total: int
    streak_count: int
    hearts: int
    league_tier: str
    created_at: datetime

    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# Content
# ---------------------------------------------------------------------------
class UnitOut(BaseModel):
    id: int
    order_index: int
    title: str
    concept_notes: str | None

    model_config = {"from_attributes": True}


class SubjectOut(BaseModel):
    id: int
    key: str
    name: str
    order_index: int
    weightage_percent: float | None
    units: list[UnitOut] = []

    model_config = {"from_attributes": True}


class SubjectSummaryOut(BaseModel):
    id: int
    key: str
    name: str
    order_index: int
    weightage_percent: float | None
    unit_count: int

    model_config = {"from_attributes": True}


class EnrollRequest(BaseModel):
    subject_id: int


class EnrollmentOut(BaseModel):
    id: int
    subject_id: int
    enrolled_at: datetime
    current_unit_id: int | None

    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# Lessons
# ---------------------------------------------------------------------------
class QuestionPromptOut(BaseModel):
    id: int
    order_index: int
    type: str
    question_text: str
    options: dict | None
    source: str
    year: int | None

    model_config = {"from_attributes": True}


class QuestionResultOut(BaseModel):
    question_id: int
    order_index: int
    selected_answer: str
    correct_answer: str
    is_correct: bool
    explanation: str | None = None


class LessonOut(BaseModel):
    id: int
    unit_id: int
    title: str
    difficulty_tier: str
    order_index: int
    question_count: int

    model_config = {"from_attributes": True}


class LessonProgressOut(BaseModel):
    status: str
    score: int
    attempts: int
    last_attempted_at: datetime | None

    model_config = {"from_attributes": True}


class LessonListItemOut(LessonOut):
    progress: LessonProgressOut | None = None


class UnitLessonGroupOut(BaseModel):
    id: int
    order_index: int
    title: str
    concept_notes: str | None
    lessons: list[LessonListItemOut] = Field(default_factory=list)

    model_config = {"from_attributes": True}


class SubjectLessonPlanOut(BaseModel):
    id: int
    key: str
    name: str
    order_index: int
    weightage_percent: float | None
    units: list[UnitLessonGroupOut] = Field(default_factory=list)

    model_config = {"from_attributes": True}


class LessonDetailOut(LessonOut):
    unit_title: str
    unit_order_index: int
    questions: list[QuestionPromptOut] = Field(default_factory=list)


class StartLessonResponse(BaseModel):
    lesson: LessonDetailOut
    progress: LessonProgressOut


class LessonAnswerIn(BaseModel):
    question_id: int
    selected_answer: str


class CheckAnswerRequest(BaseModel):
    question_id: int
    selected_answer: str


class SubmitLessonRequest(BaseModel):
    answers: list[LessonAnswerIn]


class SubmitLessonResponse(BaseModel):
    lesson_id: int
    score: int
    total_questions: int
    correct_count: int
    progress: LessonProgressOut
    results: list[QuestionResultOut] = Field(default_factory=list)
