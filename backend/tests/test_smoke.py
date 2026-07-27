import os
from pathlib import Path

TEST_DB_PATH = Path("/home/akumar/Downloads/Gate/files/backend/.pytest_smoke.db")
if TEST_DB_PATH.exists():
    TEST_DB_PATH.unlink()
os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB_PATH}"

from fastapi.testclient import TestClient

from app.database import Base, SessionLocal, engine
from app.models import Lesson, Question, Subject, Unit
from app.main import app
from seed_db import seed

Base.metadata.create_all(bind=engine)
seed("/home/akumar/Downloads/Gate/files/backend/subjects_units_seed.json")

client = TestClient(app)


def test_health():
    r = client.get("/health")
    assert r.status_code == 200


def test_full_auth_and_subjects_flow():
    # Signup
    r = client.post(
        "/auth/signup",
        json={"email": "amarjeet@example.com", "password": "supersecret123", "name": "Amarjeet"},
    )
    assert r.status_code == 201, r.text
    tokens = r.json()
    assert "access_token" in tokens and "refresh_token" in tokens

    # Duplicate signup should fail
    r = client.post(
        "/auth/signup",
        json={"email": "amarjeet@example.com", "password": "supersecret123", "name": "Amarjeet"},
    )
    assert r.status_code == 409

    # Login
    r = client.post("/auth/login", json={"email": "amarjeet@example.com", "password": "supersecret123"})
    assert r.status_code == 200, r.text
    tokens = r.json()
    access = tokens["access_token"]
    refresh = tokens["refresh_token"]

    # Wrong password
    r = client.post("/auth/login", json={"email": "amarjeet@example.com", "password": "wrong"})
    assert r.status_code == 401

    # /me requires auth
    r = client.get("/auth/me")
    assert r.status_code == 401

    r = client.get("/auth/me", headers={"Authorization": f"Bearer {access}"})
    assert r.status_code == 200
    assert r.json()["email"] == "amarjeet@example.com"
    assert r.json()["xp_total"] == 0

    # List subjects (seeded data)
    r = client.get("/subjects")
    assert r.status_code == 200
    subjects = r.json()
    assert len(subjects) == 11
    assert subjects[0]["name"] == "Engineering Mathematics & Discrete Maths"
    assert subjects[0]["unit_count"] > 0

    # Get one subject's full detail (with units)
    subject_id = subjects[0]["id"]
    r = client.get(f"/subjects/{subject_id}")
    assert r.status_code == 200
    assert len(r.json()["units"]) == subjects[0]["unit_count"]

    # Enroll (requires auth)
    r = client.post("/subjects/enroll", json={"subject_id": subject_id})
    assert r.status_code == 401  # no auth header

    r = client.post(
        "/subjects/enroll",
        json={"subject_id": subject_id},
        headers={"Authorization": f"Bearer {access}"},
    )
    assert r.status_code == 201, r.text
    enrollment = r.json()
    assert enrollment["subject_id"] == subject_id
    assert enrollment["current_unit_id"] is not None  # points at first unit

    # Enroll in a second subject too — multi-subject support
    second_subject_id = subjects[1]["id"]
    r = client.post(
        "/subjects/enroll",
        json={"subject_id": second_subject_id},
        headers={"Authorization": f"Bearer {access}"},
    )
    assert r.status_code == 201

    # Re-enrolling in the same subject is idempotent (returns existing, no duplicate)
    r = client.post(
        "/subjects/enroll",
        json={"subject_id": subject_id},
        headers={"Authorization": f"Bearer {access}"},
    )
    assert r.status_code == 201

    # My enrollments should show both subjects (progress-resume screen)
    r = client.get("/subjects/me/enrollments", headers={"Authorization": f"Bearer {access}"})
    assert r.status_code == 200
    assert len(r.json()) == 2

    # Seed a lesson with questions so the lesson engine can be exercised
    db = SessionLocal()
    try:
        first_subject = db.query(Subject).order_by(Subject.order_index).first()
        assert first_subject is not None
        first_unit = db.query(Unit).filter(Unit.subject_id == first_subject.id).order_by(Unit.order_index).first()
        assert first_unit is not None

        lesson = (
            db.query(Lesson)
            .filter(Lesson.unit_id == first_unit.id, Lesson.difficulty_tier == "foundation", Lesson.order_index == 1)
            .first()
        )
        if lesson is None:
            lesson = Lesson(
                unit_id=first_unit.id,
                title=f"Foundation: {first_unit.title}",
                difficulty_tier="foundation",
                order_index=1,
                question_count=10,
            )
            db.add(lesson)
            db.flush()

        if not lesson.questions:
            for index in range(1, 11):
                db.add(
                    Question(
                        lesson_id=lesson.id,
                        order_index=index,
                        type="mcq",
                        question_text=f"Demo question {index}?",
                        options={"A": "Option A", "B": "Option B", "C": "Option C", "D": "Option D"},
                        correct_answer="A",
                        explanation="Demo explanation",
                        source="original",
                    )
                )
        db.commit()
        lesson_id = lesson.id
    finally:
        db.close()

    r = client.get(f"/subjects/{subject_id}/lessons", headers={"Authorization": f"Bearer {access}"})
    assert r.status_code == 200, r.text
    lesson_plan = r.json()
    assert len(lesson_plan["units"]) > 0

    r = client.post(f"/lessons/{lesson_id}/start", headers={"Authorization": f"Bearer {access}"})
    assert r.status_code == 200, r.text
    started = r.json()
    assert started["lesson"]["id"] == lesson_id
    assert len(started["lesson"]["questions"]) == 10

    r = client.post(
        f"/lessons/{lesson_id}/submit",
        headers={"Authorization": f"Bearer {access}"},
        json={"answers": [{"question_id": item["id"], "selected_answer": "A"} for item in started["lesson"]["questions"]]},
    )
    assert r.status_code == 200, r.text
    submitted = r.json()
    assert submitted["score"] == 10
    assert submitted["progress"]["status"] == "completed"

    # Refresh token rotation
    r = client.post("/auth/refresh", json={"refresh_token": refresh})
    assert r.status_code == 200
    new_tokens = r.json()
    assert new_tokens["refresh_token"] != refresh

    # Old refresh token should now be revoked (rotation)
    r = client.post("/auth/refresh", json={"refresh_token": refresh})
    assert r.status_code == 401

    # Logout revokes the current refresh token
    r = client.post("/auth/logout", json={"refresh_token": new_tokens["refresh_token"]})
    assert r.status_code == 204

    r = client.post("/auth/refresh", json={"refresh_token": new_tokens["refresh_token"]})
    assert r.status_code == 401
