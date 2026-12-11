import { useEffect, useState, type MouseEvent } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Bookmark, Clock3, Moon, Newspaper, Radio, Sun, Layers, CheckCircle2, Archive, CircleDot, CircleX, ArrowUpRight, LogOut } from 'lucide-react'
import { api, signIn, signOut } from './api/client'
import { Notice } from './components/State'
import { ArticlesPage } from './pages/ArticlesPage'
import { SourcesPage } from './pages/SourcesPage'
import { RunsPage } from './pages/RunsPage'
import { GroupsPage } from './pages/GroupsPage'
import { brand, localManagement } from './brand'
import { PublicNews } from './pages/PublicNews'
import type { EditorialStatus } from './api/types'

const views = {
  articles: { label: 'Haber Akışı', icon: Newspaper },
  saved: { label: 'Kaydedilenler', icon: Bookmark },
  review: { label: 'İncelenen Haberler', icon: CircleDot, status: 'IN_REVIEW' },
  approved: { label: 'Onaylanan Haberler', icon: CheckCircle2, status: 'APPROVED' },
  rejected: { label: 'Reddedilen Haberler', icon: CircleX, status: 'REJECTED' },
  groups: { label: 'Haber Grupları', icon: Layers },
  archive: { label: 'Arşiv', icon: Archive, status: 'ARCHIVED' },
  sources: { label: 'Kaynaklar', icon: Radio },
  runs: { label: 'İşlem Geçmişi', icon: Clock3 },
} satisfies Record<string, { label: string; icon: typeof Newspaper; status?: EditorialStatus }>
type Page = keyof typeof views

export default function App() {
  const client = useQueryClient()
  const [location, setLocation] = useState(window.location.href)
  const [signedIn, setSignedIn] = useState(false)
  useEffect(() => {
    const update = () => setLocation(window.location.href)
    window.addEventListener('popstate', update)
    return () => window.removeEventListener('popstate', update)
  }, [])
  const path = new URL(location).pathname.replace(/\/$/, '') || '/'
  const view = path === '/admin' ? 'articles' : path.replace(/^\/admin\//, '')
  if (localManagement && path.startsWith('/admin') && Object.hasOwn(views, view)) {
    const navigate = (event: MouseEvent<HTMLDivElement>) => {
      if (event.defaultPrevented || event.button !== 0 || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return
      const anchor = event.target instanceof Element ? event.target.closest('a') : null
      if (!anchor || anchor.target || anchor.origin !== window.location.origin ||
          !/^\/admin(?:\/|$)/.test(anchor.pathname)) return
      event.preventDefault()
      window.history.pushState(null, '', anchor.href)
      setLocation(window.location.href)
      window.scrollTo(0, 0)
    }
    return signedIn ? <Management page={view as Page} navigate={navigate} onSignOut={() => {
      signOut()
      client.clear()
      setSignedIn(false)
    }} /> : <EditorSignIn onSuccess={() => setSignedIn(true)} />
  }
  const article = /^\/haber\/([1-9]\d*)$/.exec(path)
  return <PublicNews articleId={article ? Number(article[1]) : undefined} missing={path !== '/' && !article} />
}

function EditorSignIn({ onSuccess }: { onSuccess: () => void }) {
  const [token, setToken] = useState('')
  const [pending, setPending] = useState(false)
  const [error, setError] = useState('')
  const submit = async () => {
    setPending(true)
    setError('')
    try {
      await signIn(token.trim())
      setToken('')
      onSuccess()
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Giriş yapılamadı.')
    } finally {
      setPending(false)
    }
  }
  useEffect(() => {
    document.title = 'Yönetim girişi · ' + brand.product
    document.documentElement.dataset.theme = localStorage.getItem('seishaber-theme') === 'dark' ? 'dark' : 'light'
  }, [])
  return <div className="app-shell editor-login">
    <main>
      <h1>Yönetim girişi</h1>
      <form onSubmit={event => { event.preventDefault(); void submit() }}>
        <label htmlFor="editor-key">Editör erişim anahtarı</label>
        <input id="editor-key" type="password" autoComplete="current-password" required
          value={token} readOnly={pending} onChange={event => setToken(event.target.value)} />
        {error && <p role="alert">{error}</p>}
        <button type="submit" disabled={pending || !token.trim()}>
          {pending ? 'Doğrulanıyor…' : 'Giriş yap'}
        </button>
      </form>
      <a href="/">Haber akışına dön</a>
    </main>
  </div>
}

function Management({ page, navigate, onSignOut }: {
  page: Page; navigate: (event: MouseEvent<HTMLDivElement>) => void; onSignOut: () => void
}) {
  const client = useQueryClient()
  const view = views[page]
  const preset = 'status' in view ? view.status : undefined
  useEffect(() => { document.title = view.label + ' · Yönetim · ' + brand.product }, [view.label])
  const [dark, setDark] = useState(() => localStorage.getItem('seishaber-theme') === 'dark')
  const [notice, setNotice] = useState<{ message: string; error?: boolean } | null>(null)
  const [activeJob, setActiveJob] = useState<number | null>(() => {
    const id = Number(sessionStorage.getItem('seishaber-job'))
    return Number.isSafeInteger(id) && id > 0 ? id : null
  })
  useEffect(() => {
    if (activeJob === null) sessionStorage.removeItem('seishaber-job')
    else sessionStorage.setItem('seishaber-job', String(activeJob))
  }, [activeJob])
  const sources = useQuery({ queryKey: ['sources'], queryFn: api.sources })
  const job = useQuery({ queryKey: ['run', activeJob], queryFn: () => api.run(activeJob!), enabled: activeJob !== null, refetchInterval: q => q.state.data && ['succeeded', 'failed', 'partial'].includes(q.state.data.status) ? false : 2000 })
  useEffect(() => { document.documentElement.dataset.theme = dark ? 'dark' : 'light'; localStorage.setItem('seishaber-theme', dark ? 'dark' : 'light') }, [dark])
  useEffect(() => { if (job.data && ['succeeded', 'failed', 'partial'].includes(job.data.status)) { setNotice({ message: `Toplama işi #${job.data.id}: ${job.data.status === 'succeeded' ? 'tamamlandı' : job.data.status === 'partial' ? 'kısmen tamamlandı' : 'başarısız oldu'}.`, error: job.data.status === 'failed' }); setActiveJob(null); void client.invalidateQueries({ queryKey: ['articles'] }); void client.invalidateQueries({ queryKey: ['runs'] }) } }, [job.data, client])
  useEffect(() => { if (job.error) { setNotice({ message: job.error.message, error: true }); setActiveJob(null) } }, [job.error])
  const save = useMutation({ mutationFn: ({ id, saved }: { id: number; saved: boolean }) => api.save(id, saved), onSuccess: article => { setNotice({ message: article.saved ? 'Haber kaydedildi.' : 'Kayıt kaldırıldı.' }); void client.invalidateQueries({ queryKey: ['articles'] }); void client.invalidateQueries({ queryKey: ['article', article.id] }) }, onError: error => setNotice({ message: error.message, error: true }) })
  const toggle = useMutation({ mutationFn: ({ id, enabled }: { id: string; enabled: boolean }) => api.setSource(id, enabled), onSuccess: source => { setNotice({ message: `${source.id} ${source.enabled ? 'etkinleştirildi' : 'kapatıldı'}.` }); void client.invalidateQueries({ queryKey: ['sources'] }); void client.invalidateQueries({ queryKey: ['articles'] }) }, onError: error => setNotice({ message: error.message, error: true }) })
  const collect = useMutation({ mutationFn: (source?: string) => api.collect(source), onSuccess: accepted => { setActiveJob(accepted.job_id); setNotice({ message: `Toplama işi #${accepted.job_id} sıraya alındı.` }); void client.invalidateQueries({ queryKey: ['runs'] }) }, onError: error => setNotice({ message: error.message, error: true }) })
  return <div className="app-shell" onClick={navigate}>
    <aside className="sidebar">
      <a className="brand" href="/admin" aria-label={brand.product + ' yönetim'}>
        {brand.logoPath ? <img src={brand.logoPath} alt={brand.product} /> : <strong>{brand.product}</strong>}
      </a>
      <nav aria-label="Yönetim menüsü">
        {(Object.keys(views) as Page[]).map(key => {
          const { icon: Icon, label } = views[key]
          return <a key={key} href={'/admin/' + key} aria-current={page === key ? 'page' : undefined} title={label}>
            <Icon size={16} aria-hidden="true" /><span>{label}</span>
          </a>
        })}
      </nav>
      <div className="sidebar-bottom">
        <a href="/" title="Haber sitesini aç"><ArrowUpRight size={16} /><span>Haber sitesi</span></a>
        <button aria-label={dark ? 'Açık görünüm' : 'Koyu görünüm'} title={dark ? 'Açık görünüm' : 'Koyu görünüm'} onClick={() => setDark(!dark)}>
          {dark ? <Sun size={16} /> : <Moon size={16} />}<span>{dark ? 'Açık görünüm' : 'Koyu görünüm'}</span>
        </button>
        <button onClick={onSignOut} aria-label="Çıkış yap" title="Çıkış yap"><LogOut size={16} /><span>Çıkış yap</span></button>
      </div>
    </aside>
    <main className="main">
      <header className="toolbar"><span>Yayın yönetimi</span><span aria-hidden="true">/</span><strong>{view.label}</strong></header>
      {(['articles', 'saved', 'review', 'approved', 'rejected', 'archive'] as Page[]).includes(page) &&
        <ArticlesPage key={page} title={view.label} saved={page === 'saved'} preset={preset} sources={sources.data || []}
          onSave={(id, saved) => save.mutate({ id, saved })} saving={save.isPending} />}
      {page === 'groups' && <GroupsPage />}
      {page === 'sources' && <SourcesPage onToggle={(id, enabled) => toggle.mutate({ id, enabled })} toggling={toggle.isPending} onCollect={id => collect.mutate(id)} collecting={collect.isPending || activeJob !== null} />}
      {page === 'runs' && <RunsPage />}
    </main>
    {notice && <Notice message={notice.message} error={notice.error} dismiss={() => setNotice(null)} />}
  </div>
}
