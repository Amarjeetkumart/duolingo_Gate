export type SubjectSummary = {
  id: number
  key: string
  name: string
  order_index: number
  weightage_percent: number | null
  unit_count: number
}

export type Unit = {
  id: number
  order_index: number
  title: string
  concept_notes: string | null
}

export type SubjectDetail = {
  id: number
  key: string
  name: string
  order_index: number
  weightage_percent: number | null
  units: Unit[]
}

export type LoginRequest = {
  email: string
  password: string
}

export type SignupRequest = {
  email: string
  password: string
  name: string
}

export type TokenPair = {
  access_token: string
  refresh_token: string
  token_type: string
}

export type Enrollment = {
  id: number
  subject_id: number
  enrolled_at: string
  current_unit_id: number | null
}

export type LessonProgress = {
  status: 'locked' | 'in_progress' | 'completed'
  score: number
  attempts: number
  last_attempted_at: string | null
}

export type LessonListItem = {
  id: number
  unit_id: number
  title: string
  difficulty_tier: 'foundation' | 'easy' | 'medium' | 'hard_pyq'
  order_index: number
  question_count: number
  progress: LessonProgress | null
}

export type UnitLessonGroup = Unit & {
  lessons: LessonListItem[]
}

export type SubjectLessonPlan = {
  id: number
  key: string
  name: string
  order_index: number
  weightage_percent: number | null
  units: UnitLessonGroup[]
}

export type QuestionPrompt = {
  id: number
  order_index: number
  type: 'mcq' | 'nat' | 'fill_blank'
  question_text: string
  options: Record<string, string> | null
  source: 'original' | 'pyq'
  year: number | null
}

export type LessonDetail = {
  id: number
  unit_id: number
  title: string
  difficulty_tier: 'foundation' | 'easy' | 'medium' | 'hard_pyq'
  order_index: number
  question_count: number
  unit_title: string
  unit_order_index: number
  questions: QuestionPrompt[]
}

export type StartLessonResponse = {
  lesson: LessonDetail
  progress: LessonProgress
}

export type SubmitLessonAnswer = {
  question_id: number
  selected_answer: string
}

export type QuestionResult = {
  question_id: number
  order_index: number
  selected_answer: string
  correct_answer: string
  is_correct: boolean
  explanation?: string | null
}

export type SubmitLessonResponse = {
  lesson_id: number
  score: number
  total_questions: number
  correct_count: number
  progress: LessonProgress
  results: QuestionResult[]
}

type RequestOptions = {
  method?: 'GET' | 'POST'
  body?: unknown
  token?: string
}

export class ApiError extends Error {
  status: number

  constructor(message: string, status: number) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}

const baseUrl = (import.meta.env.VITE_API_BASE_URL as string | undefined)?.replace(/\/$/, '') ?? 'http://localhost:8000'

async function requestJson<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const response = await fetch(`${baseUrl}${path}`, {
    method: options.method ?? 'GET',
    headers: {
      'Content-Type': 'application/json',
      ...(options.token ? { Authorization: `Bearer ${options.token}` } : {}),
    },
    body: options.body !== undefined ? JSON.stringify(options.body) : undefined,
  })
  if (!response.ok) {
    let detail = `Request failed: ${response.status}`
    try {
      const payload = (await response.json()) as { detail?: string }
      if (payload.detail) {
        detail = payload.detail
      }
    } catch {
      // keep default fallback message
    }
    throw new ApiError(detail, response.status)
  }
  if (response.status === 204) {
    return {} as T
  }
  return (await response.json()) as T
}

export async function fetchSubjects() {
  return requestJson<SubjectSummary[]>('/subjects')
}

export async function fetchHealth() {
  return requestJson<{ status: string }>('/health')
}

export async function signup(payload: SignupRequest) {
  return requestJson<TokenPair>('/auth/signup', { method: 'POST', body: payload })
}

export async function login(payload: LoginRequest) {
  return requestJson<TokenPair>('/auth/login', { method: 'POST', body: payload })
}

export async function fetchSubject(subjectId: number) {
  return requestJson<SubjectDetail>(`/subjects/${subjectId}`)
}

export async function fetchMyEnrollments(token: string) {
  return requestJson<Enrollment[]>('/subjects/me/enrollments', { token })
}

export async function enrollSubject(subjectId: number, token: string) {
  return requestJson<{ id: number; subject_id: number; enrolled_at: string; current_unit_id: number | null }>('/subjects/enroll', {
    method: 'POST',
    body: { subject_id: subjectId },
    token,
  })
}

export async function fetchSubjectLessons(subjectId: number, token: string) {
  return requestJson<SubjectLessonPlan>(`/subjects/${subjectId}/lessons`, { token })
}

export async function startLesson(lessonId: number, token: string) {
  return requestJson<StartLessonResponse>(`/lessons/${lessonId}/start`, {
    method: 'POST',
    token,
  })
}

export async function submitLesson(lessonId: number, answers: SubmitLessonAnswer[], token: string) {
  return requestJson<SubmitLessonResponse>(`/lessons/${lessonId}/submit`, {
    method: 'POST',
    body: { answers },
    token,
  })
}

export async function checkLessonAnswer(lessonId: number, answer: SubmitLessonAnswer, token: string) {
  return requestJson<QuestionResult>(`/lessons/${lessonId}/check`, {
    method: 'POST',
    body: answer,
    token,
  })
}

export async function refreshAccessToken(refreshToken: string) {
  return requestJson<TokenPair>('/auth/refresh', {
    method: 'POST',
    body: { refresh_token: refreshToken },
  })
}
