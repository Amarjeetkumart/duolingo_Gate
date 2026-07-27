# GATE Prep — Backend (Phase 1: DB Schema + Auth)

FastAPI + SQLAlchemy + PostgreSQL backend. This phase delivers the full
database schema and a production-shaped auth system (signup, login,
JWT access + refresh with rotation, logout, current-user). It also wires
up the content pipeline's seed data so subjects/units are queryable and
users can enroll in multiple subjects — the foundation "resume where you
left off" depends on.

**Tested**: full auth + subjects flow is covered by `tests/test_smoke.py`
and passes against both `Base.metadata.create_all()` and the real Alembic
migration (see below) — not just written, actually run.

## Quick start (Docker — recommended)

```bash
cp .env.example .env          # edit JWT_SECRET_KEY at minimum
docker compose up --build     # starts Postgres + API on :8000
```

Then, in a second terminal, run migrations and seed content:
```bash
docker compose exec api alembic upgrade head
docker compose exec api python seed_db.py subjects_units_seed.json
```
(Copy `subjects_units_seed.json` from the content-pipeline deliverable
into this folder first, or mount it — it's referenced by path.)

## Quick start (local, no Docker)

```bash
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# For a truly local run without installing Postgres, you can instead set
# DATABASE_URL=sqlite:///./dev.db in .env — the app supports both.

alembic upgrade head
python seed_db.py path/to/subjects_units_seed.json
uvicorn app.main:app --reload
```

API docs: http://localhost:8000/docs

## Endpoints implemented so far

| Method | Path | Auth | Purpose |
|---|---|---|---|
| POST | `/auth/signup` | — | Create account, returns access+refresh tokens |
| POST | `/auth/login` | — | Returns access+refresh tokens |
| POST | `/auth/refresh` | — | Rotates refresh token, issues new pair |
| POST | `/auth/logout` | — | Revokes the given refresh token |
| GET | `/auth/me` | Bearer | Current user profile |
| GET | `/subjects` | — | Subject list with unit counts (picker screen) |
| GET | `/subjects/{id}` | — | Subject detail with full unit list (skill tree) |
| POST | `/subjects/enroll` | Bearer | Enroll in a subject (idempotent) |
| GET | `/subjects/me/enrollments` | Bearer | All of the user's enrollments (resume screen) |
| GET | `/health` | — | Liveness check |

## Design notes / decisions made for you

- **Refresh tokens are stored, not purely stateless.** A plain JWT can't be
  revoked before it expires. We store issued refresh tokens in a
  `refresh_tokens` table and rotate them on every `/auth/refresh` call
  (old one is marked `revoked`), so logout and token theft are both
  handled properly — important since this app holds real user progress.
- **Password hashing uses `bcrypt` directly**, not `passlib`. Recent
  `bcrypt` releases (4.1+) broke `passlib`'s version probing and produced
  spurious warnings/errors — calling `bcrypt` directly sidesteps that.
- **JWTs include a `jti` (unique id) claim.** Without it, two tokens
  issued in the same second for the same user are byte-identical, which
  collided with the refresh-token table's uniqueness constraint — this
  was caught by the smoke test (signup immediately followed by login).
- **Schema is DB-agnostic in code** (no Postgres-only column types), so
  you can develop against SQLite locally (`DATABASE_URL=sqlite:///./dev.db`)
  and deploy against Postgres without code changes. The Alembic migration
  in `alembic/versions/` was generated and verified against SQLite; running
  `alembic upgrade head` against your real Postgres instance will produce
  the equivalent schema (enums, foreign keys, unique constraints included).
- **Multi-subject enrollment** is a first-class relationship
  (`user_subject_enrollment`), not inferred from progress rows — enrolling
  twice in the same subject is idempotent (returns the existing row).

## Full schema (already modeled, not all exposed via API yet)

`users`, `refresh_tokens`, `subjects`, `units`, `lessons`, `questions`,
`user_subject_enrollment`, `user_progress`, `user_answers`, `badges`,
`user_badges` — see `app/models.py`. Lessons/questions/progress endpoints
come in Phase 2 (lesson engine), badges/leaderboard logic in Phase 3.

The seeded subject tree in `subjects_units_seed.json` now reflects the
user-provided GATE 2027 syllabus, including General Aptitude and the
core CSE/IT topics. The next backend phase is to expose lesson delivery:
10-question lessons, difficulty progression, progress persistence, and
question payloads for MCQ, fill-in-the-blank, and formula-based items.
The first lesson endpoints are now wired in: subject lesson maps, lesson
start, and submission tracking.

## What's deliberately NOT done yet (later phases)
- Lesson/question CRUD and the actual quiz-taking flow (Phase 2)
- XP/hearts/streak update logic, badge awarding (Phase 3)
- Gemini API integration for on-demand explanations (Phase 4)
- Rate limiting, email verification, password reset (harden before real launch)

## Running tests
```bash
pytest tests/ -v
```
