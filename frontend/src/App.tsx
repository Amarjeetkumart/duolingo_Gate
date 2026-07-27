import { FormEvent, useCallback, useEffect, useMemo, useState, type ReactNode } from 'react'
import { BrowserRouter, Link, Navigate, Route, Routes, useNavigate, useParams } from 'react-router-dom'
import {
  ApiError,
  fetchMyEnrollments,
  fetchHealth,
  enrollSubject,
  fetchSubject,
  fetchSubjectLessons,
  fetchSubjects,
  login,
  refreshAccessToken,
  signup,
  startLesson,
  checkLessonAnswer,
  submitLesson,
  type Enrollment,
  type LessonListItem,
  type QuestionResult,
  type SubjectLessonPlan,
  type SubjectSummary,
  type SubmitLessonResponse,
  type TokenPair,
} from './lib/api'

type AppAuth = {
  accessToken: string
  refreshToken: string
}

type SubjectCard = SubjectSummary & {
  tint: string
}

type ProtectedRunner = <T>(action: (token: string) => Promise<T>) => Promise<T>

type ResumeCard = {
  enrollment: Enrollment
  subjectName: string
  currentUnitTitle: string
  completedLessons: number
  totalLessons: number
  nextLesson: LessonListItem | null
}

const fallbackSubjects: SubjectSummary[] = [
  { id: 1, key: 'engg_maths', name: 'Engineering Mathematics & Discrete Maths', order_index: 1, weightage_percent: null, unit_count: 6 },
  { id: 2, key: 'digital_logic', name: 'Digital Logic', order_index: 2, weightage_percent: null, unit_count: 4 },
  { id: 3, key: 'prog_ds', name: 'Programming & Data Structures', order_index: 3, weightage_percent: null, unit_count: 3 },
  { id: 11, key: 'ga', name: 'General Aptitude', order_index: 11, weightage_percent: null, unit_count: 6 },
]

const tintByIndex = ['from-emerald-500 to-lime-400', 'from-sky-500 to-cyan-300', 'from-amber-500 to-orange-400', 'from-rose-500 to-pink-400']

function readStoredAuth(): AppAuth | null {
  const raw = localStorage.getItem('gate-auth')
  if (!raw) {
    return null
  }
  try {
    const parsed = JSON.parse(raw) as AppAuth
    if (!parsed.accessToken || !parsed.refreshToken) {
      return null
    }
    return parsed
  } catch {
    return null
  }
}

function storeAuth(tokens: TokenPair) {
  const payload: AppAuth = {
    accessToken: tokens.access_token,
    refreshToken: tokens.refresh_token,
  }
  localStorage.setItem('gate-auth', JSON.stringify(payload))
  return payload
}

function clearAuthStorage() {
  localStorage.removeItem('gate-auth')
}

function AppShell({ children, health, onLogout, isLoggedIn }: { children: ReactNode; health: 'checking' | 'ok' | 'offline'; onLogout: () => void; isLoggedIn: boolean }) {
  return (
    <div className="min-h-screen bg-radial-glow text-slate-50">
      <div className="mx-auto flex min-h-screen w-full max-w-md flex-col px-4 pb-24 pt-4">
        <header className="mb-4 rounded-3xl border border-white/10 bg-white/8 px-4 py-3 backdrop-blur-xl">
          <div className="flex items-start justify-between gap-3">
            <div>
              <p className="text-[0.65rem] font-semibold uppercase tracking-[0.35em] text-emerald-300">GateSprint</p>
              <h1 className="text-lg font-bold tracking-tight">Duolingo-style GATE Prep</h1>
            </div>
            <div className="text-right">
              <div className="flex items-center gap-2 rounded-full border border-white/10 bg-slate-900/60 px-3 py-1.5 text-xs text-slate-200">
                <span className={`h-2.5 w-2.5 rounded-full ${health === 'ok' ? 'bg-emerald-400' : health === 'offline' ? 'bg-rose-400' : 'bg-amber-300'}`} />
                {health === 'checking' ? 'Checking API' : health === 'ok' ? 'Live API' : 'Offline'}
              </div>
              {isLoggedIn ? (
                <button type="button" className="mt-2 text-xs font-semibold text-rose-300" onClick={onLogout}>
                  Log out
                </button>
              ) : (
                <Link className="mt-2 inline-block text-xs font-semibold text-sky-300" to="/login">
                  Log in
                </Link>
              )}
            </div>
          </div>
        </header>
        <main className="flex-1">{children}</main>
        <BottomNav />
      </div>
    </div>
  )
}

function BottomNav() {
  return (
    <nav className="fixed inset-x-0 bottom-0 mx-auto max-w-md border-t border-white/10 bg-slate-950/90 px-4 py-3 backdrop-blur-xl">
      <div className="grid grid-cols-4 gap-2 text-center text-xs font-semibold text-slate-400">
        <Link className="rounded-2xl px-2 py-2 transition hover:bg-white/5 hover:text-slate-200" to="/">
          Home
        </Link>
        <Link className="rounded-2xl px-2 py-2 transition hover:bg-white/5 hover:text-slate-200" to="/resume">
          Resume
        </Link>
        <Link className="rounded-2xl px-2 py-2 transition hover:bg-white/5 hover:text-slate-200" to="/login">
          Account
        </Link>
        <a className="rounded-2xl px-2 py-2 transition hover:bg-white/5 hover:text-slate-200" href="https://gate2027.iitm.ac.in/" target="_blank" rel="noreferrer">
          Syllabus
        </a>
      </div>
    </nav>
  )
}

function HomePage() {
  const [subjects, setSubjects] = useState<SubjectSummary[]>(fallbackSubjects)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    let alive = true
    fetchSubjects()
      .then((rows) => {
        if (!alive) {
          return
        }
        setSubjects(rows.length ? rows : fallbackSubjects)
      })
      .catch(() => {
        if (!alive) {
          return
        }
        setSubjects(fallbackSubjects)
      })
      .finally(() => {
        if (alive) {
          setLoading(false)
        }
      })

    return () => {
      alive = false
    }
  }, [])

  const cards: SubjectCard[] = useMemo(
    () =>
      subjects.map((subject, index) => ({
        ...subject,
        tint: tintByIndex[index % tintByIndex.length],
      })),
    [subjects],
  )

  return (
    <div className="space-y-4">
      <section className="overflow-hidden rounded-[2rem] border border-white/10 bg-slate-900/75 p-4 shadow-glow">
        <div className="relative overflow-hidden rounded-[1.6rem] bg-gradient-to-br from-emerald-500 via-lime-400 to-sky-400 p-4 text-slate-950">
          <div className="absolute inset-0 bg-[radial-gradient(circle_at_top_right,rgba(255,255,255,0.35),transparent_35%),radial-gradient(circle_at_bottom_left,rgba(255,255,255,0.18),transparent_30%)]" />
          <div className="relative">
            <p className="text-xs font-semibold uppercase tracking-[0.3em] text-slate-900/70">Today&apos;s loop</p>
            <h2 className="mt-2 text-2xl font-extrabold leading-tight">10 questions per lesson</h2>
            <p className="mt-2 text-sm font-medium text-slate-950/80">
              Move from Foundation to PYQ Sprint with saved progress and AI-based explanations.
            </p>
          </div>
        </div>
      </section>

      <section className="rounded-[2rem] border border-white/10 bg-slate-900/75 p-4">
        <div className="flex items-center justify-between">
          <div>
            <p className="text-xs font-semibold uppercase tracking-[0.3em] text-sky-300">Subjects</p>
            <h3 className="mt-1 text-xl font-bold">Choose what to study</h3>
          </div>
        </div>

        {loading ? (
          <div className="mt-4 space-y-3">
            <div className="h-24 animate-pulse rounded-3xl bg-white/6" />
            <div className="h-24 animate-pulse rounded-3xl bg-white/6" />
          </div>
        ) : (
          <div className="mt-4 space-y-3">
            {cards.map((subject, index) => (
              <Link key={subject.id} to={`/subjects/${subject.id}`} className="block overflow-hidden rounded-3xl border border-white/10 bg-slate-950/50">
                <div className={`h-2 bg-gradient-to-r ${subject.tint}`} />
                <div className="p-4">
                  <p className="text-xs font-semibold uppercase tracking-[0.25em] text-slate-400">Subject {index + 1}</p>
                  <h4 className="mt-1 text-base font-bold leading-snug text-slate-50">{subject.name}</h4>
                  <p className="mt-1 text-sm text-slate-300">{subject.unit_count} units</p>
                </div>
              </Link>
            ))}
          </div>
        )}
      </section>

      <section className="rounded-[2rem] border border-white/10 bg-white/8 p-4 backdrop-blur-xl">
        <h3 className="text-lg font-bold">Next Step</h3>
        <p className="mt-2 text-sm text-slate-300">Use Resume to continue enrolled subjects with live progress and one-tap lesson launch.</p>
        <Link to="/resume" className="mt-3 inline-block rounded-xl bg-emerald-400 px-3 py-2 text-sm font-bold text-slate-950">
          Open Resume Dashboard
        </Link>
      </section>
    </div>
  )
}

function LoginPage({ onAuth }: { onAuth: (auth: AppAuth) => void }) {
  const [mode, setMode] = useState<'login' | 'signup'>('login')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [name, setName] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const navigate = useNavigate()

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setSubmitting(true)
    setError(null)
    try {
      const tokens =
        mode === 'login'
          ? await login({ email, password })
          : await signup({ email, password, name })

      onAuth(storeAuth(tokens))
      navigate('/')
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to continue')
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <section className="rounded-[2rem] border border-white/10 bg-slate-900/75 p-4">
      <div className="mb-4 flex items-center gap-2 rounded-full border border-white/10 bg-white/8 p-1 text-sm">
        <button
          type="button"
          onClick={() => setMode('login')}
          className={`flex-1 rounded-full px-3 py-2 font-semibold ${mode === 'login' ? 'bg-emerald-400 text-slate-950' : 'text-slate-200'}`}
        >
          Login
        </button>
        <button
          type="button"
          onClick={() => setMode('signup')}
          className={`flex-1 rounded-full px-3 py-2 font-semibold ${mode === 'signup' ? 'bg-emerald-400 text-slate-950' : 'text-slate-200'}`}
        >
          Signup
        </button>
      </div>

      <form className="space-y-3" onSubmit={handleSubmit}>
        {mode === 'signup' ? (
          <label className="block text-sm">
            <span className="mb-1 block text-slate-300">Name</span>
            <input value={name} onChange={(event) => setName(event.target.value)} required className="w-full rounded-2xl border border-white/10 bg-slate-950/60 px-3 py-2" />
          </label>
        ) : null}

        <label className="block text-sm">
          <span className="mb-1 block text-slate-300">Email</span>
          <input type="email" value={email} onChange={(event) => setEmail(event.target.value)} required className="w-full rounded-2xl border border-white/10 bg-slate-950/60 px-3 py-2" />
        </label>

        <label className="block text-sm">
          <span className="mb-1 block text-slate-300">Password</span>
          <input type="password" value={password} onChange={(event) => setPassword(event.target.value)} required minLength={8} className="w-full rounded-2xl border border-white/10 bg-slate-950/60 px-3 py-2" />
        </label>

        {error ? <p className="text-sm text-rose-300">{error}</p> : null}

        <button disabled={submitting} className="w-full rounded-2xl bg-emerald-400 px-4 py-3 text-sm font-extrabold text-slate-950 disabled:opacity-60">
          {submitting ? 'Please wait...' : mode === 'login' ? 'Login' : 'Create account'}
        </button>
      </form>
    </section>
  )
}

function SubjectPage({ auth, runWithAuth }: { auth: AppAuth | null; runWithAuth: ProtectedRunner }) {
  const params = useParams<{ subjectId: string }>()
  const subjectId = Number(params.subjectId)
  const [loading, setLoading] = useState(true)
  const [subjectName, setSubjectName] = useState('')
  const [units, setUnits] = useState<{ id: number; title: string; concept_notes: string | null }[]>([])
  const [lessonUnits, setLessonUnits] = useState<{ id: number; title: string; lessons: { id: number; title: string; difficulty_tier: string; question_count: number; progress: { status: string } | null }[] }[]>([])
  const [message, setMessage] = useState<string | null>(null)

  useEffect(() => {
    let alive = true

    async function load() {
      if (!subjectId) {
        return
      }

      setLoading(true)
      try {
        const subject = await fetchSubject(subjectId)
        if (!alive) {
          return
        }
        setSubjectName(subject.name)
        setUnits(subject.units)

        if (auth?.accessToken) {
          const lessonPlan = await runWithAuth((token) => fetchSubjectLessons(subjectId, token))
          if (!alive) {
            return
          }
          setLessonUnits(lessonPlan.units)
        } else {
          setLessonUnits([])
        }
      } catch (err) {
        if (!alive) {
          return
        }
        setMessage(err instanceof Error ? err.message : 'Unable to load subject')
      } finally {
        if (alive) {
          setLoading(false)
        }
      }
    }

    load()
    return () => {
      alive = false
    }
  }, [subjectId, auth?.accessToken, runWithAuth])

  async function handleEnroll() {
    if (!auth?.accessToken) {
      setMessage('Please login first to enroll')
      return
    }
    try {
      await runWithAuth((token) => enrollSubject(subjectId, token))
      const lessonPlan = await runWithAuth((token) => fetchSubjectLessons(subjectId, token))
      setLessonUnits(lessonPlan.units)
      setMessage('Enrolled successfully')
    } catch (err) {
      setMessage(err instanceof Error ? err.message : 'Enrollment failed')
    }
  }

  if (!subjectId) {
    return <Navigate to="/" replace />
  }

  return (
    <div className="space-y-4">
      <section className="rounded-[2rem] border border-white/10 bg-slate-900/75 p-4">
        <p className="text-xs uppercase tracking-[0.3em] text-emerald-300">Subject</p>
        <h2 className="mt-1 text-2xl font-extrabold">{subjectName || 'Loading'}</h2>
        <div className="mt-3 flex gap-2">
          <button type="button" onClick={handleEnroll} className="rounded-2xl bg-emerald-400 px-4 py-2 text-sm font-bold text-slate-950">
            Enroll
          </button>
          {auth?.accessToken ? null : (
            <Link to="/login" className="rounded-2xl border border-white/10 bg-white/8 px-4 py-2 text-sm font-semibold text-slate-200">
              Login to start lessons
            </Link>
          )}
        </div>
        {message ? <p className="mt-2 text-sm text-amber-200">{message}</p> : null}
      </section>

      <section className="rounded-[2rem] border border-white/10 bg-slate-900/75 p-4">
        <h3 className="text-lg font-bold">Units</h3>
        {loading ? (
          <div className="mt-3 h-20 animate-pulse rounded-2xl bg-white/6" />
        ) : (
          <div className="mt-3 space-y-2">
            {units.map((unit) => (
              <article key={unit.id} className="rounded-2xl border border-white/10 bg-slate-950/50 p-3">
                <h4 className="font-semibold">{unit.title}</h4>
                <p className="mt-1 text-sm text-slate-300">{unit.concept_notes ?? 'Concept notes coming soon.'}</p>
              </article>
            ))}
          </div>
        )}
      </section>

      <section className="rounded-[2rem] border border-white/10 bg-slate-900/75 p-4">
        <h3 className="text-lg font-bold">Lesson Path</h3>
        {!auth?.accessToken ? (
          <p className="mt-2 text-sm text-slate-300">Login to fetch personalized lesson progress and start quizzes.</p>
        ) : loading ? (
          <div className="mt-3 h-20 animate-pulse rounded-2xl bg-white/6" />
        ) : (
          <div className="mt-3 space-y-3">
            {lessonUnits.map((unit) => (
              <article key={unit.id} className="rounded-3xl border border-white/10 bg-slate-950/50 p-3">
                <h4 className="font-semibold text-slate-100">{unit.title}</h4>
                <div className="mt-2 space-y-2">
                  {unit.lessons.map((lesson) => (
                    <Link key={lesson.id} to={`/lessons/${lesson.id}`} className="flex items-center justify-between rounded-2xl border border-white/10 bg-white/5 px-3 py-2 text-sm">
                      <div>
                        <p className="font-semibold">{lesson.title}</p>
                        <p className="text-xs text-slate-300">{lesson.difficulty_tier} • {lesson.question_count} questions</p>
                      </div>
                      <span className="text-xs uppercase tracking-[0.2em] text-emerald-300">{lesson.progress?.status ?? 'new'}</span>
                    </Link>
                  ))}
                </div>
              </article>
            ))}
          </div>
        )}
      </section>
    </div>
  )
}

function LessonPage({ auth, runWithAuth }: { auth: AppAuth | null; runWithAuth: ProtectedRunner }) {
  const params = useParams<{ lessonId: string }>()
  const lessonId = Number(params.lessonId)
  const navigate = useNavigate()
  const [loading, setLoading] = useState(true)
  const [title, setTitle] = useState('')
  const [unitTitle, setUnitTitle] = useState('')
  const [questions, setQuestions] = useState<{ id: number; question_text: string; type: string; options: Record<string, string> | null }[]>([])
  const [answers, setAnswers] = useState<Record<number, string>>({})
  const [questionIndex, setQuestionIndex] = useState(0)
  const [checkedAnswer, setCheckedAnswer] = useState<QuestionResult | null>(null)
  const [submitting, setSubmitting] = useState(false)
  const [result, setResult] = useState<SubmitLessonResponse | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    if (!auth?.accessToken || !lessonId) {
      return
    }

    let alive = true
    setLoading(true)
    runWithAuth((token) => startLesson(lessonId, token))
      .then((payload) => {
        if (!alive) {
          return
        }
        setTitle(payload.lesson.title)
        setUnitTitle(payload.lesson.unit_title)
        setQuestions(payload.lesson.questions)
      })
      .catch((err) => {
        if (!alive) {
          return
        }
        setError(err instanceof Error ? err.message : 'Unable to start lesson')
      })
      .finally(() => {
        if (alive) {
          setLoading(false)
        }
      })

    return () => {
      alive = false
    }
  }, [auth?.accessToken, lessonId, runWithAuth])

  if (!auth?.accessToken) {
    return <Navigate to="/login" replace />
  }

  if (!lessonId) {
    return <Navigate to="/" replace />
  }

  async function handleSubmitLesson() {
    setSubmitting(true)
    setError(null)
    try {
      const payload = await runWithAuth((token) =>
        submitLesson(
          lessonId,
          questions.map((question) => ({
            question_id: question.id,
            selected_answer: answers[question.id] ?? '',
          })),
          token,
        ),
      )
      setResult(payload)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to submit lesson')
    } finally {
      setSubmitting(false)
    }
  }

  async function handleCheckAnswer() {
    const question = questions[questionIndex]
    const selectedAnswer = answers[question.id]
    if (!selectedAnswer) return

    setSubmitting(true)
    setError(null)
    try {
      const payload = await runWithAuth((token) =>
        checkLessonAnswer(lessonId, { question_id: question.id, selected_answer: selectedAnswer }, token),
      )
      setCheckedAnswer(payload)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to check answer')
    } finally {
      setSubmitting(false)
    }
  }

  function handleNextQuestion() {
    if (questionIndex === questions.length - 1) {
      handleSubmitLesson()
      return
    }
    setQuestionIndex((index) => index + 1)
    setCheckedAnswer(null)
    setError(null)
  }

  return (
    <div className="space-y-4">
      <section className="rounded-[2rem] border border-white/10 bg-slate-900/75 p-4">
        <p className="text-xs uppercase tracking-[0.25em] text-amber-300">Lesson</p>
        <h2 className="mt-1 text-2xl font-extrabold">{title || 'Loading lesson'}</h2>
        {unitTitle ? <p className="mt-1 text-sm text-slate-300">Unit: {unitTitle}</p> : null}
      </section>

      {loading ? (
        <section className="h-40 animate-pulse rounded-[2rem] border border-white/10 bg-white/6" />
      ) : (
        <section className="space-y-3">
          {questions.length === 0 ? (
            <section className="rounded-3xl border border-amber-300/30 bg-amber-500/15 p-4">
              <p className="text-sm text-amber-100">This lesson currently has no questions.</p>
              <p className="mt-1 text-xs text-amber-200">Run the backend seed step again to populate starter questions for all lessons.</p>
            </section>
          ) : null}

          {questions.length > 0 && !result ? (() => {
            const question = questions[questionIndex]
            const selectedAnswer = answers[question.id]
            return (
            <article key={question.id} className="rounded-3xl border border-white/10 bg-slate-900/75 p-4">
              <div className="mb-5 flex items-center gap-3">
                <p className="shrink-0 text-xs font-bold uppercase tracking-[0.2em] text-slate-400">Question {questionIndex + 1} of {questions.length}</p>
                <div className="h-2 w-full overflow-hidden rounded-full bg-white/10">
                  <div className="h-full rounded-full bg-emerald-400 transition-all duration-300" style={{ width: `${((questionIndex + 1) / questions.length) * 100}%` }} />
                </div>
              </div>
              <h4 className="mt-1 font-semibold">{question.question_text}</h4>
              {question.type === 'mcq' && question.options ? (
                <div className="mt-3 space-y-2">
                  {Object.entries(question.options).map(([key, value]) => (
                    <label key={key} className={`flex items-center gap-2 rounded-xl border px-3 py-3 text-sm font-semibold transition ${checkedAnswer ? key === checkedAnswer.correct_answer ? 'border-emerald-400 bg-emerald-500/15 text-emerald-100' : key === checkedAnswer.selected_answer ? 'border-rose-400 bg-rose-500/15 text-rose-100' : 'border-white/10 bg-slate-950/50' : selectedAnswer === key ? 'border-sky-300 bg-sky-500/15' : 'border-white/10 bg-slate-950/50'}`}>
                      <input
                        type="radio"
                        name={`question-${question.id}`}
                        value={key}
                        checked={selectedAnswer === key}
                        disabled={Boolean(checkedAnswer)}
                        onChange={(event) =>
                          setAnswers((prev) => ({
                            ...prev,
                            [question.id]: event.target.value,
                          }))
                        }
                      />
                      <span>
                        {key}. {value}
                      </span>
                    </label>
                  ))}
                </div>
              ) : (
                <input
                  value={answers[question.id] ?? ''}
                  disabled={Boolean(checkedAnswer)}
                  onChange={(event) =>
                    setAnswers((prev) => ({
                      ...prev,
                      [question.id]: event.target.value,
                    }))
                  }
                  className="mt-3 w-full rounded-xl border border-white/10 bg-slate-950/50 px-3 py-2"
                  placeholder="Type your answer"
                />
              )}
              {checkedAnswer ? (
                <div className={`mt-4 rounded-2xl border p-3 ${checkedAnswer.is_correct ? 'border-emerald-300/40 bg-emerald-500/15' : 'border-rose-300/40 bg-rose-500/15'}`}>
                  <p className="font-bold">{checkedAnswer.is_correct ? 'Nice work — that’s correct!' : `Not quite. The correct answer is ${checkedAnswer.correct_answer}.`}</p>
                  {checkedAnswer.explanation ? <p className="mt-1 text-sm text-slate-200">{checkedAnswer.explanation}</p> : null}
                </div>
              ) : null}
              <button
                type="button"
                disabled={submitting || !selectedAnswer}
                onClick={checkedAnswer ? handleNextQuestion : handleCheckAnswer}
                className={`mt-5 w-full rounded-2xl px-4 py-3 text-sm font-extrabold disabled:opacity-50 ${checkedAnswer ? 'bg-sky-400 text-slate-950' : 'bg-emerald-400 text-slate-950'}`}
              >
                {submitting ? (checkedAnswer ? 'Finishing...' : 'Checking...') : checkedAnswer ? questionIndex === questions.length - 1 ? 'Finish lesson' : 'Continue' : 'Check'}
              </button>
            </article>
            )
          })() : null}

          {error ? <p className="text-sm text-rose-300">{error}</p> : null}

          {result ? (
            <section className="rounded-3xl border border-emerald-300/30 bg-emerald-500/15 p-4">
              <h4 className="text-lg font-bold text-emerald-200">Score: {result.score}/{result.total_questions}</h4>
              <p className="mt-1 text-sm text-emerald-100">Correct: {result.correct_count}</p>
              <p className="mt-1 text-sm text-emerald-100">Attempts: {result.progress.attempts}</p>

              <button type="button" className="mt-3 rounded-xl border border-white/20 bg-white/10 px-3 py-2 text-sm" onClick={() => navigate(-1)}>
                Back to subject
              </button>
            </section>
          ) : null}
        </section>
      )}
    </div>
  )
}

function flattenLessons(plan: SubjectLessonPlan) {
  return plan.units.flatMap((unit) => unit.lessons)
}

function computeNextLesson(plan: SubjectLessonPlan): LessonListItem | null {
  const lessons = flattenLessons(plan)
  return lessons.find((lesson) => lesson.progress?.status !== 'completed') ?? null
}

function ResumePage({ auth, runWithAuth }: { auth: AppAuth | null; runWithAuth: ProtectedRunner }) {
  const [loading, setLoading] = useState(true)
  const [cards, setCards] = useState<ResumeCard[]>([])
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    if (!auth) {
      setCards([])
      setLoading(false)
      return
    }

    let alive = true

    async function load() {
      setLoading(true)
      setError(null)
      try {
        const data = await runWithAuth(async (token) => {
          const enrollments = await fetchMyEnrollments(token)

          const rows = await Promise.all(
            enrollments.map(async (enrollment) => {
              const [subject, plan] = await Promise.all([
                fetchSubject(enrollment.subject_id),
                fetchSubjectLessons(enrollment.subject_id, token),
              ])

              const allLessons = flattenLessons(plan)
              const completedLessons = allLessons.filter((lesson) => lesson.progress?.status === 'completed').length
              const totalLessons = allLessons.length
              const nextLesson = computeNextLesson(plan)
              const currentUnit = plan.units.find((unit) => unit.id === enrollment.current_unit_id)

              return {
                enrollment,
                subjectName: subject.name,
                currentUnitTitle: currentUnit?.title ?? 'Starting unit',
                completedLessons,
                totalLessons,
                nextLesson,
              } as ResumeCard
            }),
          )

          return rows
        })

        if (!alive) {
          return
        }
        setCards(data)
      } catch (err) {
        if (!alive) {
          return
        }
        setError(err instanceof Error ? err.message : 'Unable to load resume dashboard')
      } finally {
        if (alive) {
          setLoading(false)
        }
      }
    }

    load()
    return () => {
      alive = false
    }
  }, [auth, runWithAuth])

  if (!auth) {
    return (
      <section className="rounded-[2rem] border border-white/10 bg-slate-900/75 p-4">
        <h2 className="text-xl font-bold">Resume Dashboard</h2>
        <p className="mt-2 text-sm text-slate-300">Login to see enrolled subjects and continue from your last lesson.</p>
        <Link to="/login" className="mt-3 inline-block rounded-xl bg-emerald-400 px-3 py-2 text-sm font-bold text-slate-950">
          Go to Login
        </Link>
      </section>
    )
  }

  return (
    <div className="space-y-4">
      <section className="rounded-[2rem] border border-white/10 bg-slate-900/75 p-4">
        <p className="text-xs uppercase tracking-[0.3em] text-emerald-300">Resume Dashboard</p>
        <h2 className="mt-1 text-2xl font-extrabold">Continue where you left off</h2>
      </section>

      {loading ? (
        <section className="space-y-3">
          <div className="h-24 animate-pulse rounded-3xl bg-white/6" />
          <div className="h-24 animate-pulse rounded-3xl bg-white/6" />
        </section>
      ) : error ? (
        <section className="rounded-3xl border border-rose-300/30 bg-rose-500/15 p-4 text-sm text-rose-200">{error}</section>
      ) : cards.length === 0 ? (
        <section className="rounded-3xl border border-white/10 bg-slate-900/75 p-4">
          <p className="text-sm text-slate-300">No enrollments yet. Enroll in a subject to build your personalized path.</p>
          <Link to="/" className="mt-3 inline-block rounded-xl border border-white/10 bg-white/8 px-3 py-2 text-sm">
            Browse subjects
          </Link>
        </section>
      ) : (
        <section className="space-y-3">
          {cards.map((card) => {
            const completionPercent = card.totalLessons > 0 ? Math.round((card.completedLessons / card.totalLessons) * 100) : 0
            return (
              <article key={card.enrollment.id} className="rounded-3xl border border-white/10 bg-slate-900/75 p-4">
                <h3 className="text-lg font-bold text-slate-100">{card.subjectName}</h3>
                <p className="mt-1 text-sm text-slate-300">Current unit: {card.currentUnitTitle}</p>
                <p className="mt-2 text-sm text-slate-200">Completed lessons: {card.completedLessons}/{card.totalLessons} ({completionPercent}%)</p>
                <div className="mt-2 h-2 rounded-full bg-white/10">
                  <div className="h-2 rounded-full bg-gradient-to-r from-emerald-400 to-cyan-400" style={{ width: `${completionPercent}%` }} />
                </div>
                {card.nextLesson ? (
                  <Link to={`/lessons/${card.nextLesson.id}`} className="mt-3 inline-block rounded-xl bg-emerald-400 px-3 py-2 text-sm font-bold text-slate-950">
                    Continue: {card.nextLesson.title}
                  </Link>
                ) : (
                  <p className="mt-3 text-sm text-emerald-300">All lessons completed for current syllabus path.</p>
                )}
              </article>
            )
          })}
        </section>
      )}
    </div>
  )
}

function AppRoutes() {
  const [auth, setAuth] = useState<AppAuth | null>(() => readStoredAuth())
  const [health, setHealth] = useState<'checking' | 'ok' | 'offline'>('checking')

  const runWithAuth: ProtectedRunner = useCallback(async <T,>(action: (token: string) => Promise<T>) => {
    if (!auth) {
      throw new Error('Please login to continue')
    }

    try {
      return await action(auth.accessToken)
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        const refreshed = await refreshAccessToken(auth.refreshToken)
        const nextAuth = storeAuth(refreshed)
        setAuth(nextAuth)
        return action(nextAuth.accessToken)
      }
      throw err
    }
  }, [auth])

  useEffect(() => {
    let alive = true
    fetchHealth()
      .then((payload) => {
        if (!alive) {
          return
        }
        setHealth(payload.status === 'ok' ? 'ok' : 'offline')
      })
      .catch(() => {
        if (!alive) {
          return
        }
        setHealth('offline')
      })

    return () => {
      alive = false
    }
  }, [])

  function handleLogout() {
    clearAuthStorage()
    setAuth(null)
  }

  return (
    <AppShell health={health} onLogout={handleLogout} isLoggedIn={Boolean(auth)}>
      <Routes>
        <Route path="/" element={<HomePage />} />
        <Route path="/login" element={<LoginPage onAuth={setAuth} />} />
        <Route path="/resume" element={<ResumePage auth={auth} runWithAuth={runWithAuth} />} />
        <Route path="/subjects/:subjectId" element={<SubjectPage auth={auth} runWithAuth={runWithAuth} />} />
        <Route path="/lessons/:lessonId" element={<LessonPage auth={auth} runWithAuth={runWithAuth} />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </AppShell>
  )
}

function App() {
  return (
    <BrowserRouter>
      <AppRoutes />
    </BrowserRouter>
  )
}

export default App
