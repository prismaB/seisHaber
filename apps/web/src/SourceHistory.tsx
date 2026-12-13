import {useQuery} from '@tanstack/react-query';
import {api,date,text,type RecordItem} from './api';
export function SourceHistory({sourceId}:{sourceId:string}){
 const query=useQuery({queryKey:['collection',sourceId],queryFn:()=>api<{items:RecordItem[]}>('collection/runs?sourceId='+encodeURIComponent(sourceId))});
 return <section className="history"><h3>Toplama geçmişi</h3>{query.isPending?<p>Yükleniyor…</p>:query.isError?<p role="alert">{query.error.message}</p>:<ul>{query.data.items.length?query.data.items.map(run=><li key={run.id}>{date(run.startedAt)} · {text(run.status)==='COMPLETED'?'Tamamlandı':text(run.status)==='FAILED'?'Başarısız':'İşleniyor'}<br/>{Number(run.fetchedCount??0)} gönderi · {Number(run.insertedCount??0)} yeni kayıt{run.error?<p>{text(run.error)}</p>:null}</li>):<li>Henüz toplama yapılmadı.</li>}</ul>}</section>;
}
