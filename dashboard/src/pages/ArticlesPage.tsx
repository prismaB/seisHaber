import { useEffect, useRef, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Bookmark, ChevronLeft, ChevronRight, Circle, Search, SlidersHorizontal } from 'lucide-react'
import { api, defaultArticleFilters } from '../api/client'
import type { ArticleFilters, EditorialStatus, Source } from '../api/types'
import { ArticleDetail } from '../components/ArticleDetail'
import { Empty, ErrorState, Loading } from '../components/State'
import { editorialStates, editorialText, formatDate } from '../utils'

export function ArticlesPage({ title, saved, preset, sources, onSave, saving }: {
  title: string; saved: boolean; preset?: EditorialStatus; sources: Source[]
  onSave: (id: number, saved: boolean) => void; saving: boolean
}) {
  const client = useQueryClient()
  const [filters, setFilters] = useState<ArticleFilters>({ ...defaultArticleFilters, saved, editorial_status: preset || '' })
  const [search, setSearch] = useState('')
  const [selected, setSelected] = useState<number | null>(null)
  const [checked, setChecked] = useState<number[]>([])
  const selectionTrigger = useRef<HTMLButtonElement>(null)
  const categories = useQuery({ queryKey: ['categories'], queryFn: api.categories })
  const query = useQuery({ queryKey: ['articles', filters], queryFn: () => api.articles(filters) })
  const bulk = useMutation({
    mutationFn: (status: EditorialStatus) => api.bulkStatus(checked, status),
    onSuccess: () => {
      setChecked([])
      void client.invalidateQueries({ queryKey: ['articles'] })
      void client.invalidateQueries({ queryKey: ['article'] })
    },
  })
  useEffect(() => {
    const timer = setTimeout(() => {
      setFilters(old => old.search === search ? old : { ...old, search, page: 1 })
    }, 300)
    return () => clearTimeout(timer)
  }, [search])
  const update = (patch: Partial<ArticleFilters>) => {
    setChecked([])
    setFilters(old => ({ ...old, ...patch, page: 1 }))
  }
  const turnPage = (page: number) => {
    setChecked([])
    setFilters(old => ({ ...old, page }))
  }
  const closeDetail = () => {
    setSelected(null)
    requestAnimationFrame(() => selectionTrigger.current?.focus())
  }
  const items = query.data?.items || []
  const pages = Math.max(1, Math.ceil((query.data?.total || 0) / (query.data?.page_size || 20)))
  const activeFilters = [filters.source, !preset && filters.editorial_status, filters.category, filters.tag, filters.published_from, filters.published_to, filters.sort_order === 'asc', !saved && filters.saved].filter(Boolean).length
  return <div className={'workspace' + (selected !== null ? ' with-detail' : '')}>
    <section className="list-pane" aria-labelledby="article-list-title">
      <div className="page-heading"><h1 id="article-list-title">{title}</h1></div>
      <div className="filters">
        <label className="search"><Search size={15} aria-hidden="true" />
          <input type="search" aria-label="Haber ara" placeholder="Haberlerde ara…" value={search} maxLength={200}
            onChange={event => { setChecked([]); setSearch(event.target.value) }} />
        </label>
        <details className="filter-menu">
          <summary><SlidersHorizontal size={15} /> Filtreler {activeFilters > 0 && <span>({activeFilters})</span>}</summary>
          <div className="filter-options">
            <label>Kaynak<select value={filters.source} onChange={event => update({ source: event.target.value })}>
              <option value="">Tüm kaynaklar</option>{sources.map(source => <option key={source.id}>{source.id}</option>)}
            </select></label>
            {!preset && <label>Durum<select value={filters.editorial_status} onChange={event => update({ editorial_status: event.target.value })}>
              <option value="">Tüm durumlar</option>{editorialStates.map(state => <option key={state} value={state}>{editorialText(state)}</option>)}
            </select></label>}
            <label>Kategori<select value={filters.category} onChange={event => update({ category: event.target.value })}>
              <option value="">Tüm kategoriler</option>{categories.data?.map(category => <option key={category}>{category}</option>)}
            </select></label>
            <label>Etiket<input value={filters.tag} onChange={event => update({ tag: event.target.value })} /></label>
            <label>Yayın başlangıcı<input type="date" value={filters.published_from} max={filters.published_to || undefined} onChange={event => update({ published_from: event.target.value })} /></label>
            <label>Yayın bitişi<input type="date" value={filters.published_to} min={filters.published_from || undefined} onChange={event => update({ published_to: event.target.value })} /></label>
            <label>Sıralama<select value={filters.sort_order} onChange={event => update({ sort_order: event.target.value === 'asc' ? 'asc' : 'desc' })}>
              <option value="desc">En yeni</option><option value="asc">En eski</option>
            </select></label>
            {!saved && <label className="saved-filter"><input type="checkbox" checked={filters.saved} onChange={event => update({ saved: event.target.checked })} /> Yalnızca kaydedilenler</label>}
            <a href="/admin/groups">Gruplanmış haberleri görüntüle</a>
            {activeFilters > 0 && <button onClick={() => update({ ...defaultArticleFilters, search: filters.search, saved, editorial_status: preset || '' })}>Filtreleri temizle</button>}
          </div>
        </details>
      </div>
      {checked.length > 0 && <div className="bulk-bar">
        <strong>{checked.length} haber seçildi</strong>
        <select aria-label="Toplu durum" value="" onChange={event => bulk.mutate(event.target.value as EditorialStatus)} disabled={bulk.isPending}>
          <option value="" disabled>Durum değiştir…</option>{editorialStates.map(state => <option key={state} value={state}>{editorialText(state)}</option>)}
        </select>
        {bulk.error && <span role="alert">{bulk.error.message}</span>}
      </div>}
      <div className="list-summary" aria-live="polite">{query.data ? query.data.total + ' haber' : 'Haberler'}</div>
      <div className="article-list">
        {query.isLoading ? <Loading label="Haberler yükleniyor…" /> : query.error ? <ErrorState error={query.error} retry={() => void query.refetch()} /> : items.length === 0 ?
          <Empty title="Haber bulunamadı" detail="Aramayı veya filtreleri değiştirebilirsiniz." /> : items.map(article =>
            <div className={'article-row' + (selected === article.id ? ' selected' : '')} key={article.id}>
              <label className="row-check"><input type="checkbox" checked={checked.includes(article.id)} aria-label={article.title + ' haberini seç'}
                onChange={() => setChecked(old => old.includes(article.id) ? old.filter(id => id !== article.id) : [...old, article.id])} /></label>
              <button className="article-main" aria-expanded={selected === article.id} onClick={event => {
                selectionTrigger.current = event.currentTarget
                setSelected(article.id)
              }}>
                <span className="row-status" data-status={article.editorial_status}><Circle size={13} aria-hidden="true" />{editorialText(article.editorial_status)}</span>
                <strong title={article.title}>{article.title}</strong>
                <span className="row-source">{article.source_name || article.source_id}</span>
                <span className="row-category" title={[article.editorial_category || article.category, ...(article.editorial_tags || article.tags || [])].filter(Boolean).join(' · ')}>
                  {[article.editorial_category || article.category, ...(article.editorial_tags || article.tags || [])].filter(Boolean).join(' · ')}
                </span>
                <time className="row-date" dateTime={article.published_at || undefined}>{formatDate(article.published_at)}</time>
              </button>
              <button className="save-icon" aria-label={article.saved ? 'Kaydı kaldır' : 'Haberi kaydet'} aria-pressed={article.saved} disabled={saving}
                onClick={() => onSave(article.id, !article.saved)}><Bookmark size={15} fill={article.saved ? 'currentColor' : 'none'} /></button>
            </div>)}
      </div>
      <nav className="pagination" aria-label="Haber sayfaları"><span>{filters.page} / {pages} sayfa</span><div>
        <button aria-label="Önceki sayfa" disabled={filters.page <= 1} onClick={() => turnPage(filters.page - 1)}><ChevronLeft size={17} /></button>
        <button aria-label="Sonraki sayfa" disabled={!query.data || filters.page >= pages} onClick={() => turnPage(filters.page + 1)}><ChevronRight size={17} /></button>
      </div></nav>
    </section>
    {selected !== null && <ArticleDetail key={selected} id={selected} onClose={closeDetail} onSave={onSave} saving={saving} />}
  </div>
}
