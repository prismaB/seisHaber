import type { Article, ArticleFilters, ArticleGroup, ArticlePage, CollectionAccepted, EditorNote, EditorialStatus, Job, PublicArticle, RunsResponse, Source } from './types'

const base = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/$/, '')

export class ApiError extends Error {
  constructor(message: string, readonly status: number) { super(message) }
}

let editorToken: string | undefined

async function request<T>(path: string, init?: RequestInit, token?: string): Promise<T> {
  const headers = new Headers(init?.headers)
  if (init?.body) headers.set('Content-Type', 'application/json')
  if (token) headers.set('Authorization', 'Bearer ' + token)
  let response: Response
  try { response = await fetch(`${base}${path}`, { ...init, headers }) }
  catch { throw new Error('API sunucusuna ulaşılamıyor.') }
  if (!response.ok) {
    const payload: unknown = await response.json().catch(() => null)
    const detail = payload && typeof payload === 'object' && 'detail' in payload ? (payload as { detail: unknown }).detail : null
    const known: Record<string, string> = {
      'Database unavailable or schema not migrated': 'Veritabanına ulaşılamıyor veya şema güncel değil.',
      'No sources enabled': 'Etkin kaynak bulunmuyor.',
      'Collection already running for a selected source': 'Seçili kaynak için toplama işlemi zaten sürüyor.',
      'Editor access is not configured': 'Editör erişimi sunucuda yapılandırılmamış.',
      'Invalid editor credentials': 'Editör erişim anahtarı geçersiz.',
      'Source is not available for public news': 'Bu kaynak haber akışında kullanılamıyor.',
      'Unknown source': 'Bilinmeyen kaynak.',
      'Invalid publication date range': 'Yayın tarihi aralığı geçersiz.',
      'Article not found': 'Haber bulunamadı.',
      'Source not found': 'Kaynak bulunamadı.',
      'Collection job not found': 'Toplama işi bulunamadı.',
    }
    throw new ApiError(typeof detail === 'string' ? known[detail] || `İstek başarısız oldu (${response.status}).` : `İstek başarısız oldu (${response.status}).`, response.status)
  }
  return response.status === 204 ? undefined as T : response.json() as Promise<T>
}

export const defaultArticleFilters: ArticleFilters = {
  page: 1, search: '', source: '', published_from: '', published_to: '',
  sort_order: 'desc', saved: false, editorial_status: '', category: '', tag: '',
}

function editorRequest<T>(path: string, init?: RequestInit) {
  return request<T>(path, init, editorToken)
}

export async function signIn(token: string) {
  await request<void>('/api/admin/session', undefined, token)
  editorToken = token
}

export function signOut() { editorToken = undefined }

export const publicApi = {
  articles: (page: number, search: string, source: string) => {
    const params = new URLSearchParams({ page: String(page) })
    if (search.trim()) params.set('search', search.trim())
    if (source) params.set('source', source)
    return request<ArticlePage<PublicArticle>>(`/api/articles?${params}`)
  },
  article: (id: number) => request<PublicArticle>(`/api/articles/${id}`),
  sources: () => request<Source[]>('/api/sources'),
}

export const api = {
  articles: (filters: ArticleFilters) => {
    const params = new URLSearchParams({ page: String(filters.page), page_size: '20', sort_by: 'published_at', sort_order: filters.sort_order })
    if (filters.search.trim()) params.set('search', filters.search.trim())
    if (filters.source) params.set('source', filters.source)
    if (filters.published_from) params.set('published_from', filters.published_from)
    if (filters.published_to) params.set('published_to', filters.published_to)
    if (filters.saved) params.set('saved', 'true')
    if (filters.editorial_status) params.set('editorial_status', filters.editorial_status)
    if (filters.category) params.set('category', filters.category)
    if (filters.tag.trim()) params.set('tag', filters.tag.trim())
    return editorRequest<ArticlePage>(`/api/admin/articles?${params}`)
  },
  article: (id: number) => editorRequest<Article>(`/api/admin/articles/${id}`),
  save: (id: number, saved: boolean) => editorRequest<Article>(`/api/articles/${id}/saved`, { method: 'PATCH', body: JSON.stringify({ saved }) }),
  sources: () => editorRequest<Source[]>('/api/admin/sources'),
  setSource: (id: string, enabled: boolean) => editorRequest<Source>(`/api/sources/${encodeURIComponent(id)}`, { method: 'PATCH', body: JSON.stringify({ enabled }) }),
  collect: (source?: string) => editorRequest<CollectionAccepted>('/api/collect', { method: 'POST', body: JSON.stringify(source ? { source } : {}) }),
  runs: () => editorRequest<RunsResponse>('/api/runs?limit=50'),
  run: (id: number) => editorRequest<Job>(`/api/runs/${id}`),
  categories: () => editorRequest<string[]>('/api/editorial/categories'),
  editorial: (id: number, patch: Partial<Pick<Article, 'editorial_status' | 'editorial_category' | 'editorial_tags'>>) => editorRequest<Article>(`/api/articles/${id}/editorial`, { method: 'PATCH', body: JSON.stringify(patch) }),
  bulkStatus: (article_ids: number[], status: EditorialStatus) => editorRequest<{ updated: number }>(`/api/editorial/bulk-status`, { method: 'POST', body: JSON.stringify({ article_ids, status }) }),
  notes: (id: number) => editorRequest<EditorNote[]>(`/api/articles/${id}/notes`),
  addNote: (id: number, body: string) => editorRequest<EditorNote>(`/api/articles/${id}/notes`, { method: 'POST', body: JSON.stringify({ body }) }),
  editNote: (id: number, body: string) => editorRequest<EditorNote>(`/api/notes/${id}`, { method: 'PATCH', body: JSON.stringify({ body }) }),
  removeNote: (id: number) => editorRequest<void>(`/api/notes/${id}`, { method: 'DELETE' }),
  groups: (status?: string) => editorRequest<ArticleGroup[]>(`/api/groups${status ? `?status=${status}` : ''}`),
  refreshSuggestions: () => editorRequest<{ candidates: number; created: number }>('/api/groups/suggestions/refresh', { method: 'POST' }),
  createGroup: (article_ids: number[], primary_article_id: number) => editorRequest<ArticleGroup>('/api/groups', { method: 'POST', body: JSON.stringify({ article_ids, primary_article_id }) }),
  confirmGroup: (id: number, primary_article_id: number) => editorRequest<ArticleGroup>(`/api/groups/${id}/confirm`, { method: 'POST', body: JSON.stringify({ primary_article_id }) }),
  rejectGroup: (id: number) => editorRequest<ArticleGroup>(`/api/groups/${id}/reject`, { method: 'POST' }),
  addGroupArticle: (id: number, article_id: number) => editorRequest<ArticleGroup>(`/api/groups/${id}/articles`, { method: 'POST', body: JSON.stringify({ article_id }) }),
  removeGroupArticle: (id: number, article_id: number) => editorRequest<ArticleGroup>(`/api/groups/${id}/articles/${article_id}`, { method: 'DELETE' }),
  setPrimary: (id: number, article_id: number) => editorRequest<ArticleGroup>(`/api/groups/${id}/primary`, { method: 'PATCH', body: JSON.stringify({ article_id }) }),
}
