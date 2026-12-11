import { useEffect, useRef, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { ArrowUpRight, Bookmark, X } from 'lucide-react'
import { api } from '../api/client'
import type { EditorialStatus } from '../api/types'
import { ErrorState, Loading } from './State'
import { editorialStates, editorialText, formatDate } from '../utils'

export function ArticleDetail({ id, onClose, onSave, saving }: { id: number; onClose: () => void; onSave: (id: number, saved: boolean) => void; saving: boolean }) {
  const client = useQueryClient()
  const query = useQuery({ queryKey: ['article', id], queryFn: () => api.article(id) })
  const notes = useQuery({ queryKey: ['notes', id], queryFn: () => api.notes(id) })
  const categories = useQuery({ queryKey: ['categories'], queryFn: api.categories })
  const [noteText, setNoteText] = useState('')
  const [tagDraft, setTagDraft] = useState<string | null>(null)
  const [editingNote, setEditingNote] = useState<number | null>(null)
  const close = useRef<HTMLButtonElement>(null)
  const tags = tagDraft ?? (query.data?.editorial_tags || []).join(', ')
  const groups = useQuery({ queryKey: ['groups', 'CONFIRMED'], queryFn: () => api.groups('CONFIRMED') })
  const relatedGroups = groups.data?.filter(group => group.articles.some(member => member.id === id))
  useEffect(() => { close.current?.focus() }, [])
  const editorial = useMutation({ mutationFn: (patch: { editorial_status?: EditorialStatus; editorial_category?: string | null; editorial_tags?: string[] }) => api.editorial(id, patch), onSuccess: (article, patch) => { client.setQueryData(['article', id], article); if (patch.editorial_tags) setTagDraft(null); void client.invalidateQueries({ queryKey: ['article', id] }); void client.invalidateQueries({ queryKey: ['articles'] }) } })
  const noteChange = useMutation({ mutationFn: () => editingNote === null ? api.addNote(id, noteText) : api.editNote(editingNote, noteText), onSuccess: () => { setNoteText(''); setEditingNote(null); void client.invalidateQueries({ queryKey: ['notes', id] }) } })
  const removeNote = useMutation({ mutationFn: api.removeNote, onSuccess: () => void client.invalidateQueries({ queryKey: ['notes', id] }) })
  const article = query.data
  const candidate = article?.original_url || article?.canonical_url
  const url = candidate && /^https?:\/\//i.test(candidate) ? candidate : null
  return <aside className="detail" aria-label="Haber detayı" onKeyDown={event => { if (event.key === 'Escape') onClose() }}><div className="detail-head"><span>Haber detayı</span><button ref={close} className="icon-button" onClick={onClose} aria-label="Detayı kapat"><X size={17} /></button></div>
    {query.isLoading ? <Loading /> : query.error ? <ErrorState error={query.error} retry={() => void query.refetch()} /> : article && <div className="detail-body"><div className="eyebrow">{article.source_name || article.source_id}</div><h2>{article.title}</h2><div className="detail-actions"><button disabled={saving} onClick={() => onSave(article.id, !article.saved)}><Bookmark size={15} fill={article.saved ? 'currentColor' : 'none'} />{article.saved ? 'Kaydı kaldır' : 'Kaydet'}</button>{url && <a href={url} target="_blank" rel="noopener noreferrer">Orijinali aç <ArrowUpRight size={15} /></a>}</div>{article.description && <div className="description">{article.description}</div>}
      <section className="editor-section"><h3>Editoryal işlem</h3><label>Durum<select aria-label="Durum" value={article.editorial_status} disabled={editorial.isPending} onChange={e => editorial.mutate({ editorial_status: e.target.value as EditorialStatus })}>{editorialStates.map(state => <option key={state} value={state}>{editorialText(state)}</option>)}</select></label><label>Kategori<select aria-label="Kategori" value={article.editorial_category || ''} disabled={editorial.isPending} onChange={e => editorial.mutate({ editorial_category: e.target.value || null })}><option value="">Kategori seçilmedi</option>{categories.data?.map(category => <option key={category}>{category}</option>)}</select></label><label>Etiketler<input value={tags} disabled={editorial.isPending} onChange={e => setTagDraft(e.target.value)} placeholder="Virgülle ayırın" /></label><button disabled={editorial.isPending} onClick={() => editorial.mutate({ editorial_tags: tags.split(',').map(tag => tag.trim()).filter(Boolean) })}>Etiketleri kaydet</button>{editorial.error && <span className="result-error">{editorial.error.message}</span>}<small>Kaynak kategorisi: {article.category || 'Yok'}</small></section>
      <section className="editor-section"><h3>Editör notları</h3>{notes.data?.map(note => <div className="editor-note" key={note.id}><p>{note.body}</p><small>{formatDate(note.updated_at)}</small><div><button onClick={() => { setEditingNote(note.id); setNoteText(note.body) }}>Düzenle</button><button onClick={() => removeNote.mutate(note.id)}>Sil</button></div></div>)}<textarea aria-label="Editör notu" value={noteText} onChange={e => setNoteText(e.target.value)} maxLength={5000} placeholder="Haber hakkında editör notu…" /><button disabled={!noteText.trim() || noteChange.isPending} onClick={() => noteChange.mutate()}>{editingNote === null ? 'Not ekle' : 'Notu kaydet'}</button>{editingNote !== null && <button onClick={() => { setEditingNote(null); setNoteText('') }}>Vazgeç</button>}{noteChange.error && <span className="result-error">{noteChange.error.message}</span>}{removeNote.error && <p role="alert">{removeNote.error.message}</p>}{notes.error && <p role="alert">{notes.error.message}</p>}</section>
      <section className="editor-section"><h3>İlgili haber grupları</h3>
        {groups.isPending ? <span>Gruplar yükleniyor…</span> : groups.error ? <p role="alert">{groups.error.message}</p> : relatedGroups?.length ?
          relatedGroups.map(group => <a key={group.id} href={'/admin/groups#group-' + group.id}>Grup #{group.id}</a>) : <small>Listelenen onaylı gruplarda yer almıyor.</small>}
      </section>
      <dl className="meta"><div><dt>Kaynak</dt><dd>{article.source_name || article.source_id}</dd></div><div><dt>Yayın tarihi</dt><dd>{formatDate(article.published_at)}</dd></div><div><dt>Toplanma tarihi</dt><dd>{formatDate(article.collected_at)}</dd></div><div><dt>Kalıcı kayıt ID</dt><dd>#{article.id}</dd></div><div><dt>Orijinal bağlantı</dt><dd className="url">{url ? <a href={url} target="_blank" rel="noopener noreferrer">{url}</a> : 'Bağlantı yok'}</dd></div></dl></div>}
  </aside>
}
