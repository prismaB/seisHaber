import { useQuery } from '@tanstack/react-query'
import { Radio, RefreshCw } from 'lucide-react'
import { api } from '../api/client'
import { Empty, ErrorState, Loading } from '../components/State'

export function SourcesPage({ onToggle, toggling, onCollect, collecting }: { onToggle: (id: string, enabled: boolean) => void; toggling: boolean; onCollect: (id: string) => void; collecting: boolean }) {
  const query = useQuery({ queryKey: ['sources'], queryFn: api.sources })
  return <section className="full-page"><div className="page-heading"><div><h1>Kaynaklar</h1><p>Haber akışına bağlı yayınlar ve toplama denetimleri</p></div></div><div className="section-label">KAYITLI KAYNAKLAR</div>{query.isLoading ? <Loading /> : query.error ? <ErrorState error={query.error} retry={() => void query.refetch()} /> : !query.data?.length ? <Empty title="Kayıtlı kaynak bulunamadı" /> : <div className="source-list">{query.data.map(source => <div className="source-row" key={source.id}><div className="source-identity"><span className="source-icon"><Radio size={17} /></span><div><strong>{source.id}</strong><span>{source.enabled ? 'Etkin kaynak' : 'Devre dışı'}</span></div></div><div className="source-actions"><span className={`status-dot ${source.enabled ? 'active' : ''}`} /> <span>{source.enabled ? 'Etkin' : 'Kapalı'}</span><button disabled={!source.enabled || collecting} onClick={() => onCollect(source.id)}><RefreshCw size={15} /> Topla</button><label className="switch"><input type="checkbox" checked={source.enabled} disabled={toggling || collecting} onChange={e => onToggle(source.id, e.target.checked)} aria-label={`${source.id} kaynağını ${source.enabled ? 'kapat' : 'etkinleştir'}`} /><span /></label></div></div>)}</div>}</section>
}
