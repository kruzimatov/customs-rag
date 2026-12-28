import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api, call } from '@/shared/api'
import type { components } from '@/shared/api/schema'

type S = components['schemas']
export type DocumentRow = S['DocumentRow']
export type VersionInfo = S['VersionInfo']
export type Preview = S['Preview']
export type PreviewChunk = S['PreviewChunk']
export type Job = S['Job']
export type FeedbackRow = S['FeedbackRow']
export type FeedbackKind = 'all' | 'down' | 'unanswered'
export type Overview = S['Overview']
export type UserRow = S['UserRow']
export type AuditRow = S['AuditRow']
export type QuestionRow = S['QuestionRow']
export type QuestionDetail = S['QuestionDetail']
export type QuestionKind = 'all' | 'slow' | 'not_found' | 'down'

export const adminKeys = {
  documents: ['admin', 'documents'] as const,
  document: (lexId: string) => ['admin', 'documents', lexId] as const,
  preview: (versionId: string) => ['admin', 'preview', versionId] as const,
  jobs: ['admin', 'jobs'] as const,
  job: (jobId: string) => ['admin', 'jobs', jobId] as const,
  usage: ['admin', 'usage'] as const,
  feedback: (kind: FeedbackKind) => ['admin', 'feedback', kind] as const,
  overview: (days: number) => ['admin', 'overview', days] as const,
  users: ['admin', 'users'] as const,
  audit: ['admin', 'audit'] as const,
  questions: (kind: QuestionKind) => ['admin', 'questions', kind] as const,
  question: (messageId: string) => ['admin', 'question', messageId] as const,
}

const POLL_MS = 1500
const busy = (job?: Job) => job?.state === 'queued' || job?.state === 'running'

export function useDocuments() {
  return useQuery({ queryKey: adminKeys.documents, queryFn: () => call(api.GET('/admin/documents')) })
}

export function useDocument(lexId: string) {
  return useQuery({
    queryKey: adminKeys.document(lexId),
    queryFn: () => call(api.GET('/admin/documents/{lexId}', { params: { path: { lexId } } })),
  })
}

export function usePreview(versionId: string) {
  return useQuery({
    queryKey: adminKeys.preview(versionId),
    queryFn: () => call(api.GET('/admin/versions/{versionId}/preview', { params: { path: { versionId } } })),
  })
}

export function useAddDocument() {
  return useMutation({ mutationFn: (url: string) => call(api.POST('/admin/documents', { body: { url } })) })
}

export function useUploadDocument() {
  return useMutation({
    mutationFn: async ({ file, lexId }: { file: File; lexId: string }) =>
      call(
        api.POST('/admin/documents/upload', {
          body: { lex_id: lexId, filename: file.name, content_base64: await toBase64(file) },
        }),
      ),
  })
}

async function toBase64(file: File): Promise<string> {
  const bytes = new Uint8Array(await file.arrayBuffer())
  let binary = ''
  for (let i = 0; i < bytes.length; i += 0x8000)
    binary += String.fromCharCode(...bytes.subarray(i, i + 0x8000))
  return btoa(binary)
}

export function usePublish() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (versionId: string) =>
      call(api.POST('/admin/versions/{versionId}/publish', { params: { path: { versionId } } })),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: adminKeys.jobs }),
  })
}

/** One job, polled while it runs; when it ends, document lists are refetched and onEnd runs once. */
export function useJob(jobId: string | null, onEnd: (job: Job) => void) {
  const queryClient = useQueryClient()
  return useQuery({
    queryKey: adminKeys.job(jobId ?? ''),
    enabled: jobId !== null,
    queryFn: async () => {
      const job = await call(api.GET('/admin/jobs/{jobId}', { params: { path: { jobId: jobId! } } }))
      if (!busy(job)) {
        void queryClient.invalidateQueries({ queryKey: ['admin'] })
        onEnd(job)
      }
      return job
    },
    refetchInterval: (query) => (busy(query.state.data) ? POLL_MS : false),
  })
}

export function useJobs() {
  return useQuery({
    queryKey: adminKeys.jobs,
    queryFn: () => call(api.GET('/admin/jobs')),
    refetchInterval: (query) => (query.state.data?.some(busy) ? POLL_MS : false),
  })
}

export function useRetryJob() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (jobId: string) =>
      call(api.POST('/admin/jobs/{jobId}/retry', { params: { path: { jobId } } })),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: adminKeys.jobs }),
  })
}

export function useSetSearchable(lexId: string) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (searchable: boolean) =>
      call(
        api.PATCH('/admin/documents/{lexId}/searchable', {
          params: { path: { lexId } },
          body: { searchable },
        }),
      ),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: adminKeys.documents }),
  })
}

export function useUsage() {
  return useQuery({ queryKey: adminKeys.usage, queryFn: () => call(api.GET('/admin/usage')) })
}

export function useFeedback(kind: FeedbackKind) {
  return useQuery({
    queryKey: adminKeys.feedback(kind),
    queryFn: () => call(api.GET('/admin/feedback', { params: { query: { kind } } })),
  })
}

export function useOverview(days: number) {
  return useQuery({
    queryKey: adminKeys.overview(days),
    queryFn: () => call(api.GET('/admin/overview', { params: { query: { days } } })),
  })
}

export function useUsers() {
  return useQuery({ queryKey: adminKeys.users, queryFn: () => call(api.GET('/admin/users')) })
}

export function useUpdateUser() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: ({ userId, ...body }: { userId: string; role?: 'user' | 'admin'; blocked?: boolean }) =>
      call(api.PATCH('/admin/users/{userId}', { params: { path: { userId } }, body })),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['admin'] }),
  })
}

export function useAudit() {
  return useQuery({ queryKey: adminKeys.audit, queryFn: () => call(api.GET('/admin/audit')) })
}

export function useQuestions(kind: QuestionKind) {
  return useQuery({
    queryKey: adminKeys.questions(kind),
    queryFn: () => call(api.GET('/admin/questions', { params: { query: { kind } } })),
  })
}

export function useQuestion(messageId: string | null) {
  return useQuery({
    queryKey: adminKeys.question(messageId ?? ''),
    queryFn: () =>
      call(api.GET('/admin/questions/{messageId}', { params: { path: { messageId: messageId! } } })),
    enabled: messageId !== null,
  })
}

/** The asker's email; the server writes every call to the audit log, so it is fetched only on an explicit click. */
export function useRevealAsker() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (messageId: string) =>
      call(api.POST('/admin/questions/{messageId}/reveal', { params: { path: { messageId } } })),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: adminKeys.audit }),
  })
}
