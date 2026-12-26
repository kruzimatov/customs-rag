import { http, HttpResponse } from 'msw'
import type { DocumentRow, Job, Preview, VersionInfo } from '@/features/admin/api'
import { env } from '@/shared/config/env'
import { db, newId } from './db'

const url = (path: string) => `${env.apiBaseUrl}${path}`
const now = () => new Date().toISOString()

/** A small admin backend: two acts, version history, publish jobs that finish on the next poll. */
const state = {
  documents: new Map<string, DocumentRow>(),
  versions: new Map<string, VersionInfo>(),
  jobs: new Map<string, Job>(),
}

export function resetAdmin() {
  state.documents.clear()
  state.versions.clear()
  state.jobs.clear()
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
  http.get(url('/admin/feedback'), () => forbidden() ?? HttpResponse.json([])),
]
