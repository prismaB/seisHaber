import { useEffect, useState } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { api } from '../api/client'
import type { ArticleGroup } from '../api/types'
import { Empty, ErrorState, Loading } from '../components/State'

export function GroupsPage() {
  const client = useQueryClient()
  const suggested = useQuery({ queryKey: ['groups', 'SUGGESTED'], queryFn: () => api.groups('SUGGESTED') })
  const confirmed = useQuery({ queryKey: ['groups', 'CONFIRMED'], queryFn: () => api.groups('CONFIRMED') })
  const [search, setSearch] = useState('')
  const matches = (group: ArticleGroup) => group.articles.some(article =>
    (article.title + ' ' + article.source_id).toLocaleLowerCase('tr-TR').includes(search.trim().toLocaleLowerCase('tr-TR')),
  )
  const suggestions = suggested.data?.filter(matches)
  const confirmedGroups = confirmed.data?.filter(matches)
  useEffect(() => {
    if (confirmed.data && location.hash.startsWith('#group-')) {
      document.getElementById(location.hash.slice(1))?.scrollIntoView()
    }
  }, [confirmed.data])
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [ids, setIds] = useState('')
  const [primary, setPrimary] = useState('')
  const [member, setMember] = useState<Record<number, string>>({})
  const [chosen, setChosen] = useState<Record<number, number>>({})
  const act = async (operation: () => Promise<unknown>) => {
    setBusy(true); setError('')
    try { await operation(); void client.invalidateQueries({ queryKey: ['groups'] }) }
    catch (cause) { setError(cause instanceof Error ? cause.message : 'İşlem başarısız oldu.') }
    finally { setBusy(false) }
  }
  const create = () => {
    const articleIds = ids.split(',').map(value => Number(value.trim())).filter(value => Number.isInteger(value) && value > 0)
    void act(() => api.createGroup(articleIds, Number(primary)))
  }
  const groupCard = (group: ArticleGroup, suggestion: boolean) => <div className="group-card" key={group.id} id={'group-' + group.id}><div className="run-top"><strong>Grup #{group.id}</strong><span>{suggestion ? 'Öneri · editör onayı bekliyor' : 'Onaylandı'}</span></div><div className="group-members">{group.articles.map(article => <div key={article.id}><strong>#{article.id} · {article.source_id}</strong><span>{article.title}</span>{!suggestion && <div className="group-actions"><button disabled={busy} onClick={() => void act(() => api.setPrimary(group.id, article.id))}>{group.primary_article_id === article.id ? 'Ana haber' : 'Ana haber seç'}</button><button disabled={busy} onClick={() => void act(() => api.removeGroupArticle(group.id, article.id))}>Gruptan çıkar</button></div>}</div>)}</div>{suggestion ? <div className="group-actions"><select aria-label={`Grup ${group.id} ana haber`} value={chosen[group.id] || ''} onChange={event => setChosen(old => ({ ...old, [group.id]: Number(event.target.value) }))}><option value="">Ana haberi seçin</option>{group.articles.map(article => <option key={article.id} value={article.id}>#{article.id} · {article.source_id}</option>)}</select><button disabled={busy || !chosen[group.id]} onClick={() => void act(() => api.confirmGroup(group.id, chosen[group.id]))}>Grubu onayla</button><button disabled={busy} onClick={() => void act(() => api.rejectGroup(group.id))}>Öneriyi reddet</button></div> : <div className="group-actions"><input aria-label={`Grup ${group.id} yeni haber ID`} placeholder="Eklenecek haber ID" type="number" min="1" value={member[group.id] || ''} onChange={event => setMember(old => ({ ...old, [group.id]: event.target.value }))} /><button disabled={busy || !member[group.id]} onClick={() => void act(() => api.addGroupArticle(group.id, Number(member[group.id])))}>Haber ekle</button></div>}</div>
  return <section className="full-page"><div className="page-heading"><div><h1>Haber Grupları</h1><p>Benzer başlıklar yalnızca önerilir; grup kararını editör verir.</p></div><button disabled={busy} onClick={() => void act(api.refreshSuggestions)}>Önerileri tara</button></div>{error && <div className="group-error">{error}</div>}
    <div className="group-search"><label>Gruplanmış haberlerde ara
      <input value={search} onChange={event => setSearch(event.target.value)} placeholder="Haber başlığı veya kaynak" />
    </label></div>
    <div className="section-label">ÖNERİLEN GRUPLAR</div>{suggested.isLoading ? <Loading /> : suggested.error ? <ErrorState error={suggested.error} retry={() => void suggested.refetch()} /> : suggestions?.length ? <div className="group-list">{suggestions.map(group => groupCard(group, true))}</div> : <Empty title={search ? "Eşleşen öneri yok" : "Öneri yok"} detail={search ? undefined : "Benzer haberleri taramak için düğmeye basın."} />}
    <div className="section-label secondary-label">ONAYLI GRUPLAR</div>{confirmed.isLoading ? <Loading /> : confirmed.error ? <ErrorState error={confirmed.error} retry={() => void confirmed.refetch()} /> : confirmedGroups?.length ? <div className="group-list">{confirmedGroups.map(group => groupCard(group, false))}</div> : <Empty title={search ? "Eşleşen onaylı grup yok" : "Onaylı grup yok"} />}
    <div className="section-label secondary-label">ELLE GRUP OLUŞTUR</div><div className="manual-group"><label>Haber ID’leri<input value={ids} onChange={event => setIds(event.target.value)} placeholder="Örn. 12, 24" /></label><label>Ana haber ID<input value={primary} onChange={event => setPrimary(event.target.value)} type="number" min="1" /></label><button disabled={busy || !ids || !primary} onClick={create}>Grup oluştur</button></div>
  </section>
}
