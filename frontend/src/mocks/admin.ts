import { http, HttpResponse } from 'msw'
import type {
  AuditRow,
  DocumentRow,
  FeedbackRow,
  Job,
  Preview,
  QuestionDetail,
  UserRow,
  VersionInfo,
} from '@/features/admin/api'
import { env } from '@/shared/config/env'
import { db, newId } from './db'

const url = (path: string) => `${env.apiBaseUrl}${path}`
const now = () => new Date().toISOString()

/** A small admin backend: two acts, version history, publish jobs that finish on the next poll. */
const state = {
  documents: new Map<string, DocumentRow>(),
  versions: new Map<string, VersionInfo>(),
  jobs: new Map<string, Job>(),
  users: new Map<string, UserRow>(),
  audit: [] as AuditRow[],
}

const FEEDBACK: FeedbackRow[] = [
  {
    message_id: 'm-down',
    question: 'Какие документы нужны для ввоза лекарств?',
    answer: 'Нужен рецепт врача и декларация.',
    status: 'answered',
    feedback: 'down',
    comment: 'Не хватает норм по количеству',
    user_email: 'user@example.com',
    citations: [],
    created_at: now(),
  },
  {
    message_id: 'm-nf',
    question: 'Как оформить ввоз дрона?',
    answer: 'В предоставленных документах ответ не найден.',
    status: 'not_found',
    feedback: null,
    comment: null,
    user_email: 'user@example.com',
    citations: [],
    created_at: now(),
  },
]

const QUESTIONS: QuestionDetail[] = [
  {
    message_id: 'q-1',
    question: 'Сколько наличной валюты можно вывезти?',
    status: 'answered',
    feedback: null,
    user_ref: 'U-4b1494',
    total_ms: 13200,
    answer_model: 'qwen',
    created_at: now(),
    answer: 'Можно вывезти до 100 млн сумов без декларирования.',
    citations: [],
    steps: [
      { step: 'rewrite', ms: 1100 },
      { step: 'retrieve', ms: 4200 },
      { step: 'decide', ms: 3900 },
      { step: 'generate', ms: 3800 },
      { step: 'verify', ms: 5 },
      { step: 'respond', ms: 2 },
    ],
    models: { chat: 'qwen', answer: 'qwen', embed: 'BAAI/bge-m3' },
    search_question: 'Сколько наличной валюты можно вывезти из Узбекистана без декларирования?',
    candidates: 250,
    shown: ['lex-1/p-5'],
    selected: ['lex-1/p-5'],
    attempts: 1,
  },
  {
    message_id: 'q-2',
    question: 'Как приготовить плов?',
    status: 'not_found',
    feedback: null,
    user_ref: 'U-9c02aa',
    total_ms: 3100,
    answer_model: 'qwen',
    created_at: now(),
    answer: 'В предоставленных документах ответ не найден.',
    citations: [],
    steps: [
      { step: 'rewrite', ms: 900 },
      { step: 'retrieve', ms: 2100 },
      { step: 'not_found', ms: 1 },
    ],
    models: { chat: 'qwen', answer: 'qwen', embed: 'BAAI/bge-m3' },
    search_question: 'Как приготовить плов?',
    candidates: 250,
    shown: [],
    selected: [],
    attempts: 0,
  },
]
const ASKERS: Record<string, string> = { 'q-1': 'demo@example.com', 'q-2': 'user@example.com' }

function log(action: AuditRow['action'], target: string, detail: string | null = null) {
  state.audit.unshift({
    id: state.audit.length + 1,
    actor: db.me?.email ?? null,
    action,
    target,
    detail,
    created_at: now(),
  })
}

export function resetAdmin() {
  state.documents.clear()
  state.versions.clear()
  state.jobs.clear()
  state.users.clear()
  state.audit = []
  for (const [id, email, role] of [
    ['u_demo', 'demo@example.com', 'admin'],
    ['u-2', 'user@example.com', 'user'],
  ] as const)
    state.users.set(id, {
      id,
      email,
      name: null,
      surname: null,
      role,
      blocked: false,
      questions: 3,
      last_active: now(),
      created_at: now(),
    })
  for (const [lexId, title, count] of [
    [
      '2978666',
      'Об утверждении Положения о порядке ввоза и вывоза лекарственных средств физическими лицами',
      21,
    ],
    ['4445290', 'Таможенный кодекс Республики Узбекистан', 812],
  ] as const) {
    const id = newId('v')
    state.versions.set(id, {
      id,
      lex_id: lexId,
      version: 1,
      status: 'published',
      source: 'import',
      created_by: null,
      created_at: now(),
      published_at: now(),
    })
    state.documents.set(lexId, {
      lex_id: lexId,
      title,
      status: 'in_force',
      searchable: true,
      chunk_count: count,
      version: 1,
      updated_at: now(),
    })
  }
}
resetAdmin()

const forbidden = () =>
  db.me?.role === 'admin'
    ? null
    : HttpResponse.json(
        { code: 'forbidden', message: 'Доступ только для администратора' },
        { status: db.me ? 403 : 401 },
      )

function preview(v: VersionInfo): Preview {
  return {
    version: v,
    title: state.documents.get(v.lex_id)?.title ?? `Act ${v.lex_id}`,
    status: 'in_force',
    entry_into_force: '2016-06-13',
    chunks: [
      {
        id: `lex-${v.lex_id}/main/p-1`,
        path: 'Постановление > п. 1',
        text: '1. Утвердить Положение.',
        inferred: false,
        change: 'same',
      },
      {
        id: `lex-${v.lex_id}/pril-1/p-6`,
        path: 'Положение > п. 6',
        text: '6. Новая редакция пункта.',
        inferred: false,
        change: 'changed',
      },
      {
        id: `lex-${v.lex_id}/pril-1/p-7`,
        path: 'Положение > п. 7',
        text: '7. Новый пункт.',
        inferred: true,
        change: 'added',
      },
    ],
    removed: [`lex-${v.lex_id}/pril-1/intro`],
    warnings: ['1 номер пункта угадан парсером, сверьте с источником'],
  }
}

function draft(lexId: string, source: VersionInfo['source']): VersionInfo {
  const versions = [...state.versions.values()].filter((v) => v.lex_id === lexId).map((v) => v.version)
  const v: VersionInfo = {
    id: newId('v'),
    lex_id: lexId,
    version: 1 + Math.max(0, ...versions),
    status: 'draft',
    source,
    created_by: db.me?.email ?? null,
    created_at: now(),
    published_at: null,
  }
  state.versions.set(v.id, v)
  return v
}

function publish(v: VersionInfo): Job {
  for (const other of state.versions.values())
    if (other.lex_id === v.lex_id && other.status === 'published') other.status = 'superseded'
  Object.assign(v, { status: 'published', published_at: now() })
  const doc = state.documents.get(v.lex_id)
  if (doc) Object.assign(doc, { version: v.version, updated_at: now() })
  const job: Job = {
    id: newId('j'),
    kind: 'publish',
    version_id: v.id,
    lex_id: v.lex_id,
    state: 'running',
    progress: 10,
    error: null,
    created_by: db.me?.email ?? null,
    created_at: now(),
    started_at: now(),
    finished_at: null,
  }
  state.jobs.set(job.id, job)
  return job
}

export const adminHandlers = [
  http.get(url('/admin/documents'), () => forbidden() ?? HttpResponse.json([...state.documents.values()])),
  http.post(url('/admin/documents'), async ({ request }) => {
    const denied = forbidden()
    if (denied) return denied
    const { url: link } = (await request.json()) as { url: string }
    const lexId = /lex\.uz\/(?:\w\w\/)?docs\/(\d+)/.exec(link)?.[1]
    if (!lexId)
      return HttpResponse.json(
        {
          code: 'invalid_document',
          message: 'Это не ссылка на документ lex.uz (нужно https://lex.uz/docs/<номер>)',
        },
        { status: 400 },
      )
    return HttpResponse.json(draft(lexId, 'lex_url'), { status: 201 })
  }),
  http.post(url('/admin/documents/upload'), async ({ request }) => {
    const denied = forbidden()
    if (denied) return denied
    const { lex_id: lexId } = (await request.json()) as { lex_id: string }
    return HttpResponse.json(draft(lexId, 'docx'), { status: 201 })
  }),
  http.get(url('/admin/documents/:lexId'), ({ params }) => {
    const denied = forbidden()
    if (denied) return denied
    const lexId = params.lexId as string
    const versions = [...state.versions.values()]
      .filter((v) => v.lex_id === lexId)
      .toSorted((a, b) => b.version - a.version)
    if (!versions.length)
      return HttpResponse.json({ code: 'not_found', message: 'Документ не найден' }, { status: 404 })
    return HttpResponse.json({ document: state.documents.get(lexId) ?? null, versions })
  }),
  http.patch(url('/admin/documents/:lexId/searchable'), async ({ params, request }) => {
    const denied = forbidden()
    if (denied) return denied
    const doc = state.documents.get(params.lexId as string)!
    doc.searchable = ((await request.json()) as { searchable: boolean }).searchable
    return HttpResponse.json(doc)
  }),
  http.get(url('/admin/versions/:id/preview'), ({ params }) => {
    const denied = forbidden()
    if (denied) return denied
    const v = state.versions.get(params.id as string)
    return v
      ? HttpResponse.json(preview(v))
      : HttpResponse.json({ code: 'not_found', message: 'Версия не найдена' }, { status: 404 })
  }),
  http.post(url('/admin/versions/:id/publish'), ({ params }) => {
    const denied = forbidden()
    if (denied) return denied
    return HttpResponse.json(publish(state.versions.get(params.id as string)!), { status: 202 })
  }),
  http.get(url('/admin/jobs'), () => forbidden() ?? HttpResponse.json([...state.jobs.values()].toReversed())),
  http.get(url('/admin/jobs/:id'), ({ params }) => {
    const denied = forbidden()
    if (denied) return denied
    const job = state.jobs.get(params.id as string)!
    Object.assign(job, { state: 'done', progress: 100, finished_at: now() })
    return HttpResponse.json(job)
  }),
  http.post(url('/admin/jobs/:id/retry'), ({ params }) => {
    const denied = forbidden()
    if (denied) return denied
    const job = state.jobs.get(params.id as string)!
    return HttpResponse.json(publish(state.versions.get(job.version_id!)!), { status: 202 })
  }),
  http.get(
    url('/admin/usage'),
    () =>
      forbidden() ??
      HttpResponse.json({
        days: [
          {
            day: new Date().toLocaleDateString('sv-SE', { timeZone: 'Asia/Tashkent' }),
            questions: 12,
            cost_usd: 0.094,
          },
        ],
        limit_usd: 2,
      }),
  ),
  http.get(url('/admin/feedback'), ({ request }) => {
    const kind = new URL(request.url).searchParams.get('kind') ?? 'all'
    const rows = FEEDBACK.filter(
      (f) => kind === 'all' || (kind === 'down' ? f.feedback === 'down' : f.status === 'not_found'),
    )
    return forbidden() ?? HttpResponse.json(rows)
  }),
  http.get(url('/admin/overview'), ({ request }) => {
    const days = Number(new URL(request.url).searchParams.get('days') ?? 7)
    const per_day = Array.from({ length: days }, (_, i) => ({
      day: new Date(Date.now() - (days - 1 - i) * 86_400_000).toISOString().slice(0, 10),
      answered: (i * 7) % 5,
      not_found: i % 3 === 0 ? 1 : 0,
      clarification: i % 4 === 0 ? 1 : 0,
    }))
    const sum = (k: 'answered' | 'not_found' | 'clarification') => per_day.reduce((n, d) => n + d[k], 0)
    return (
      forbidden() ??
      HttpResponse.json({
        days,
        questions: sum('answered') + sum('not_found') + sum('clarification'),
        answered: sum('answered'),
        not_found: sum('not_found'),
        clarification: sum('clarification'),
        feedback_up: 4,
        feedback_down: 1,
        active_users: 2,
        new_users: 1,
        total_users: state.users.size,
        median_seconds: 21.4,
        cost_usd: 0.42,
        documents: state.documents.size,
        hidden_documents: [...state.documents.values()].filter((d) => !d.searchable).length,
        per_day,
        unanswered: FEEDBACK.filter((f) => f.status === 'not_found'),
      })
    )
  }),
  http.get(url('/admin/users'), () => forbidden() ?? HttpResponse.json([...state.users.values()])),
  http.patch(url('/admin/users/:id'), async ({ params, request }) => {
    const denied = forbidden()
    if (denied) return denied
    const user = state.users.get(params.id as string)
    if (!user)
      return HttpResponse.json({ code: 'not_found', message: 'Пользователь не найден' }, { status: 404 })
    if (user.email === db.me?.email)
      return HttpResponse.json(
        { code: 'forbidden', message: 'Свою роль и доступ изменить нельзя' },
        { status: 403 },
      )
    const body = (await request.json()) as { role?: UserRow['role']; blocked?: boolean }
    if (body.role && body.role !== user.role) log('role_changed', user.email, `${user.role} → ${body.role}`)
    if (body.blocked !== undefined && body.blocked !== user.blocked)
      log(body.blocked ? 'blocked' : 'unblocked', user.email)
    const updated = { ...user, ...body }
    state.users.set(user.id, updated)
    return HttpResponse.json(updated)
  }),
  http.get(url('/admin/questions'), ({ request }) => {
    const kind = new URL(request.url).searchParams.get('kind') ?? 'all'
    const keep = (q: QuestionDetail) =>
      kind === 'all' ||
      (kind === 'slow' && (q.total_ms ?? 0) > 30000) ||
      (kind === 'not_found' && q.status === 'not_found') ||
      (kind === 'down' && q.feedback === 'down')
    return (
      forbidden() ??
      HttpResponse.json(
        QUESTIONS.filter(keep).map(
          ({ message_id, question, status, feedback, user_ref, total_ms, answer_model, created_at }) => ({
            message_id,
            question,
            status,
            feedback,
            user_ref,
            total_ms,
            answer_model,
            created_at,
          }),
        ),
      )
    )
  }),
  http.get(url('/admin/questions/:id'), ({ params }) => {
    const q = QUESTIONS.find((x) => x.message_id === params.id)
    return (
      forbidden() ??
      (q
        ? HttpResponse.json(q)
        : HttpResponse.json({ code: 'not_found', message: 'Вопрос не найден' }, { status: 404 }))
    )
  }),
  http.post(url('/admin/questions/:id/reveal'), ({ params }) => {
    const email = ASKERS[String(params.id)]
    if (!email) return HttpResponse.json({ code: 'not_found', message: 'Вопрос не найден' }, { status: 404 })
    log('user_revealed', email, `вопрос ${String(params.id).slice(0, 8)}`)
    return forbidden() ?? HttpResponse.json({ email })
  }),
  http.get(url('/admin/audit'), () => forbidden() ?? HttpResponse.json(state.audit)),
]
