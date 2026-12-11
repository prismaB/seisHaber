// Mirrors the FastAPI OpenAPI 3.1 schema in api/server.py.
export interface PublicArticle {
  id: number; source_id: string; source_name?: string | null; title: string;
  description?: string | null; canonical_url?: string | null; original_url?: string | null;
  published_at?: string | null; collected_at: string; author?: string | null;
  category?: string | null; tags?: string[] | null; language?: string | null;
}
export interface Article extends PublicArticle {
  saved: boolean;
  editorial_status: EditorialStatus; editorial_category?: string | null; editorial_tags?: string[] | null;
}
export type EditorialStatus = 'NEW' | 'IN_REVIEW' | 'APPROVED' | 'REJECTED' | 'ARCHIVED'
export interface EditorNote { id: number; article_id: number; owner_id: string | null; body: string; created_at: string; updated_at: string }
export interface GroupMember { id: number; source_id: string; title: string }
export interface ArticleGroup { id: number; status: 'SUGGESTED' | 'CONFIRMED' | 'REJECTED'; primary_article_id: number | null; created_at: string; updated_at: string; articles: GroupMember[] }
export interface ArticlePage<T = Article> { items: T[]; total: number; page: number; page_size: number }
export interface Source { id: string; enabled: boolean }
export interface CollectionAccepted { job_id: number; status: string; sources: string[] }
export interface Job { id: number; requested_source?: string | null; status: string; results?: Record<string, unknown>[] | null; created_at: string; finished_at?: string | null }
export interface RunsResponse { jobs: Job[]; source_runs: Record<string, unknown>[] }
export interface ArticleFilters { page: number; search: string; source: string; published_from: string; published_to: string; sort_order: 'asc' | 'desc'; saved: boolean; editorial_status: string; category: string; tag: string }
