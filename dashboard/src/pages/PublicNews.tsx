import { useEffect, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { ArrowLeft, ArrowRight, ArrowUpRight, Search } from 'lucide-react'
import { ApiError, publicApi } from '../api/client'
import type { PublicArticle } from '../api/types'
import { brand, localManagement } from '../brand'
import { Empty, ErrorState, Loading } from '../components/State'
import { formatDate } from '../utils'

function Byline({ article }: { article: PublicArticle }) {
  return <div className="news-byline">
    <span>{article.source_name || article.source_id}</span>
    {article.published_at && <time dateTime={article.published_at}>{formatDate(article.published_at)}</time>}
  </div>
}

function NewsFeed() {
  const params = new URLSearchParams(location.search)
  const pageValue = Number(params.get('sayfa'))
  const page = Number.isSafeInteger(pageValue) && pageValue > 0 ? pageValue : 1
  const [search, setSearch] = useState(params.get('q') || '')
  const sources = useQuery({ queryKey: ['public-sources'], queryFn: publicApi.sources })
  const enabledSources = sources.data || []
  const requestedSource = params.get('kaynak') || ''
  const source = enabledSources.find(item => item.id === requestedSource)?.id || ''
  const unavailableSource = Boolean(requestedSource && sources.isSuccess && !source)
  const term = (params.get('q') || '').slice(0, 200)
  const query = useQuery({
    queryKey: ['articles', 'public', page, term, source],
    queryFn: () => publicApi.articles(page, term, source),
    enabled: !requestedSource || Boolean(source),
  })
  const pages = Math.max(1, Math.ceil((query.data?.total || 0) / (query.data?.page_size || 20)))
  const pageUrl = (target: number) => {
    const next = new URLSearchParams()
    if (term) next.set('q', term)
    if (source) next.set('kaynak', source)
    if (target > 1) next.set('sayfa', String(target))
    return next.size ? '/?' + next : '/'
  }
  return <>
    <header className="news-intro"><h1>Teknoloji <span>haberleri</span></h1></header>
    <section className="news-content" aria-label="Haber akışı">
      <form className="news-filters" action="/" role="search">
        <label className="news-search"><Search size={18} aria-hidden="true" />
          <input type="search" name="q" aria-label="Haberlerde ara" placeholder="Haberlerde ara…" value={search} maxLength={200} onChange={event => setSearch(event.target.value)} />
        </label>
        <select name="kaynak" aria-label="Haber kaynağı" defaultValue={source} key={sources.isSuccess ? source : 'loading'}>
          <option value="">Tüm kaynaklar</option>
          {enabledSources.map(item => <option key={item.id} value={item.id}>{item.id}</option>)}
        </select>
        <button className="news-button">Ara</button>
      </form>
      {unavailableSource || (requestedSource && query.error instanceof ApiError && query.error.status === 422) ?
        <div className="state column" role="status">
          <strong>Bu kaynak haber akışında kullanılamıyor.</strong>
          <a className="news-back" href={term ? '/?' + new URLSearchParams({ q: term }) : '/'}>Tüm kaynaklara dön</a>
        </div> : requestedSource && sources.error ? <ErrorState error={sources.error} retry={() => void sources.refetch()} /> : query.isPending ? <Loading label="Haberler yükleniyor…" /> : query.error ? <ErrorState error={query.error} retry={() => void query.refetch()} /> : query.data?.items.length ? <>
        <ul className="news-list">{query.data.items.map(article => <li key={article.id}>
          <article className="news-story">
            <Byline article={article} />
            <h2><a href={'/haber/' + article.id}>{article.title}<ArrowRight size={19} aria-hidden="true" /></a></h2>
            {article.description && <p>{article.description}</p>}
          </article>
        </li>)}</ul>
        <nav className="news-pages" aria-label="Haber sayfaları">
          {page > 1 && <a href={pageUrl(page - 1)}><ArrowLeft size={16} /> Önceki</a>}
          <span>Sayfa {page} / {pages}</span>
          {page < pages && <a href={pageUrl(page + 1)}>Sonraki <ArrowRight size={16} /></a>}
        </nav>
      </> : <Empty title="Haber bulunamadı" detail="Aramanızı veya haber kaynağını değiştirebilirsiniz." />}
    </section>
  </>
}

function NewsDetail({ id }: { id: number }) {
  const query = useQuery({ queryKey: ['public-article', id], queryFn: () => publicApi.article(id) })
  const article = query.data
  const missing = query.error instanceof ApiError && query.error.status === 404
  useEffect(() => {
    document.title = (article?.title || (missing ? 'Haber bulunamadı' : 'Haber detayı')) + ' · ' + brand.product
  }, [article?.title, missing])
  const url = article?.original_url || article?.canonical_url
  return <section className="news-content news-detail">
    <a className="news-back" href={document.referrer.startsWith(location.origin + '/?') ? document.referrer : '/'}><ArrowLeft size={17} /> Haber akışına dön</a>
    {query.isLoading ? <Loading /> : missing ? <h1>Haber bulunamadı</h1> : query.error ? <ErrorState error={query.error} retry={() => void query.refetch()} /> : article && <article>
      <Byline article={article} />
      <h1>{article.title}</h1>
      {article.description && <p>{article.description}</p>}
      {url && /^https?:\/\//i.test(url) && <a className="news-button" href={url} target="_blank" rel="noopener noreferrer">Haberi kaynağında oku <ArrowUpRight size={17} /></a>}
    </article>}
  </section>
}

export function PublicNews({ articleId, missing }: { articleId?: number; missing?: boolean }) {
  useEffect(() => {
    if (!articleId) document.title = brand.product + (missing ? ' · Sayfa bulunamadı' : ' · Teknoloji Haberleri')
  }, [articleId, missing])
  return <div className="news-site">
    <header className="news-header">
      <a href="/" className="news-brand" aria-label={brand.product + ' ana sayfa'}>
        {brand.logoPath ? <img src={brand.logoPath} alt={brand.product} /> : brand.product}
      </a>
      <nav aria-label="Site gezinmesi"><a href="/" aria-current={!articleId && !missing ? 'page' : undefined}>Haber Akışı</a></nav>
      <span className="news-club">{brand.club}</span>
    </header>
    <main>{missing ? <div className="news-content news-detail"><h1>Sayfa bulunamadı</h1><a className="news-back" href="/">Haber akışına dön</a></div> : articleId ? <NewsDetail id={articleId} /> : <NewsFeed />}</main>
    <footer className="news-footer">
      <div className="news-footer-inner"><a className="news-brand" href="/">{brand.product}</a><span>{brand.club} Teknoloji Kulübü</span>
        {localManagement && <a href="/admin">Yerel yönetim <ArrowUpRight size={14} /></a>}
      </div>
    </footer>
  </div>
}
