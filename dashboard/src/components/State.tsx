import { AlertCircle, LoaderCircle } from 'lucide-react'

export function Loading({ label = 'Yükleniyor…' }: { label?: string }) { return <div className="state" role="status"><LoaderCircle className="spin" size={18} />{label}</div> }
export function Empty({ title, detail }: { title: string; detail?: string }) { return <div className="state column"><strong>{title}</strong>{detail && <span>{detail}</span>}</div> }
export function ErrorState({ error, retry }: { error: Error; retry?: () => void }) { return <div className="state column error" role="alert"><AlertCircle size={19} /><strong>Veriler yüklenemedi</strong><span>{error.message}</span>{retry && <button onClick={retry}>Yeniden dene</button>}</div> }
export function Notice({ message, error = false, dismiss }: { message: string; error?: boolean; dismiss: () => void }) { return <div className={`notice ${error ? 'error' : ''}`} role="status">{message}<button aria-label="Bildirimi kapat" onClick={dismiss}>×</button></div> }
