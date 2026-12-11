import { useEffect, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Bookmark, Clock3, Moon, Newspaper, Radio, Sun, Layers, CheckCircle2, Archive } from 'lucide-react'
import { api } from './api/client'
import { Notice } from './components/State'
import { ArticlesPage } from './pages/ArticlesPage'
import { SourcesPage } from './pages/SourcesPage'
import { RunsPage } from './pages/RunsPage'
import { GroupsPage } from './pages/GroupsPage'

type Page = 'articles' | 'saved' | 'approved' | 'archived' | 'groups' | 'sources' | 'runs'
const labels: Record<Page, string> = { articles: 'Haber Akışı', saved: 'Kaydedilenler', approved: 'Onaylananlar', archived: 'Arşiv', groups: 'Haber Grupları', sources: 'Kaynaklar', runs: 'İşlem Geçmişi' }
const icons = { articles: Newspaper, saved: Bookmark, approved: CheckCircle2, archived: Archive, groups: Layers, sources: Radio, runs: Clock3 }

export default function App() {
  const client = useQueryClient()
  const [page, setPage] = useState<Page>('articles')
  const [dark, setDark] = useState(() => localStorage.getItem('seishaber-theme') === 'dark')
  const [notice, setNotice] = useState<{ message: string; error?: boolean } | null>(null)
  const [activeJob, setActiveJob] = useState<number | null>(null)
  const sources = useQuery({ queryKey: ['sources'], queryFn: api.sources })
  const job = useQuery({ queryKey: ['run', activeJob], queryFn: () => api.run(activeJob!), enabled: activeJob !== null, refetchInterval: q => q.state.data && ['succeeded', 'failed', 'partial'].includes(q.state.data.status) ? false : 2000 })
  useEffect(() => { document.documentElement.dataset.theme = dark ? 'dark' : 'light'; localStorage.setItem('seishaber-theme', dark ? 'dark' : 'light') }, [dark])
  useEffect(() => { if (job.data && ['succeeded', 'failed', 'partial'].includes(job.data.status)) { setNotice({ message: `Toplama işi #${job.data.id}: ${job.data.status === 'succeeded' ? 'tamamlandı' : job.data.status === 'partial' ? 'kısmen tamamlandı' : 'başarısız oldu'}.`, error: job.data.status === 'failed' }); setActiveJob(null); void client.invalidateQueries({ queryKey: ['articles'] }); void client.invalidateQueries({ queryKey: ['runs'] }) } }, [job.data, client])
  useEffect(() => { if (job.error) { setNotice({ message: job.error.message, error: true }); setActiveJob(null) } }, [job.error])
  const save = useMutation({ mutationFn: ({ id, saved }: { id: number; saved: boolean }) => api.save(id, saved), onSuccess: article => { setNotice({ message: article.saved ? 'Haber kaydedildi.' : 'Kayıt kaldırıldı.' }); void client.invalidateQueries({ queryKey: ['articles'] }); void client.invalidateQueries({ queryKey: ['article', article.id] }) }, onError: error => setNotice({ message: error.message, error: true }) })
  const toggle = useMutation({ mutationFn: ({ id, enabled }: { id: string; enabled: boolean }) => api.setSource(id, enabled), onSuccess: source => { setNotice({ message: `${source.id} ${source.enabled ? 'etkinleştirildi' : 'kapatıldı'}.` }); void client.invalidateQueries({ queryKey: ['sources'] }); void client.invalidateQueries({ queryKey: ['articles'] }) }, onError: error => setNotice({ message: error.message, error: true }) })
  const collect = useMutation({ mutationFn: (source?: string) => api.collect(source), onSuccess: accepted => { setActiveJob(accepted.job_id); setNotice({ message: `Toplama işi #${accepted.job_id} sıraya alındı.` }); void client.invalidateQueries({ queryKey: ['runs'] }) }, onError: error => setNotice({ message: error.message, error: true }) })
  return <div className="app-shell"><aside className="sidebar"><div className="brand"><span className="brand-mark">sh.</span><span><strong>seisHaber</strong><small>EDİTÖR MASASI</small></span></div><div className="nav-label">ÇALIŞMA ALANI</div><nav aria-label="Ana menü">{(Object.keys(labels) as Page[]).map(key => { const Icon = icons[key]; return <button key={key} className={page === key ? 'active' : ''} onClick={() => setPage(key)}><Icon size={17} strokeWidth={1.8} />{labels[key]}</button> })}</nav><div className="sidebar-bottom"><span className="sidebar-caption">ÜNİVERSİTE BT KULÜBÜ</span><button onClick={() => setDark(!dark)}>{dark ? <Sun size={16} /> : <Moon size={16} />}{dark ? 'Açık görünüm' : 'Koyu görünüm'}</button></div></aside><main className="main"><header className="toolbar"><div className="breadcrumbs">Çalışma alanı <span>/</span> <strong>{labels[page]}</strong></div><div className="toolbar-right"><span className={`connection-dot ${sources.error ? 'offline' : ''}`} />{sources.error ? 'API erişilemiyor' : 'Yönetim paneli'}</div></header>{(page === 'articles' || page === 'saved' || page === 'approved' || page === 'archived') && <ArticlesPage key={page} saved={page === 'saved'} preset={page === 'approved' ? 'APPROVED' : page === 'archived' ? 'ARCHIVED' : undefined} sources={sources.data || []} onSave={(id, saved) => save.mutate({ id, saved })} saving={save.isPending} onCollect={() => collect.mutate(undefined)} collecting={collect.isPending || activeJob !== null} />}{page === 'groups' && <GroupsPage />}{page === 'sources' && <SourcesPage onToggle={(id, enabled) => toggle.mutate({ id, enabled })} toggling={toggle.isPending} onCollect={id => collect.mutate(id)} collecting={collect.isPending || activeJob !== null} />}{page === 'runs' && <RunsPage />}</main>{notice && <Notice message={notice.message} error={notice.error} dismiss={() => setNotice(null)} />}</div>
}
