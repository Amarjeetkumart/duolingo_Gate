# GateSprint Frontend

Mobile-first React UI for GATE CSE/IT + General Aptitude prep.

## Stack
- React 18
- Vite
- TypeScript
- Tailwind CSS

## What is started
- Duolingo-style home screen
- Login and signup screen wired to backend auth
- Resume dashboard from enrollments + lesson progress
- Subject detail screen with units and lesson-path cards
- Lesson play screen with start and submit flow
- Lesson result review with correct answers and explanation placeholders
- Automatic access-token refresh on 401 responses
- Live subject fetch from the FastAPI backend
- Offline fallback cards

## Setup
```bash
cd frontend
cp .env.example .env
npm install
npm run dev
```

The app expects the backend at `VITE_API_BASE_URL`.

## Current screen routes
- `/` home with subject list
- `/resume` enrolled subjects and continue cards
- `/login` login/signup
- `/subjects/:subjectId` subject details and lessons
- `/lessons/:lessonId` lesson play and submission
