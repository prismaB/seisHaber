import type { EditorialStatus } from './api/types'

export const editorialStates: EditorialStatus[] = ['NEW', 'IN_REVIEW', 'APPROVED', 'REJECTED', 'ARCHIVED']

export function formatDate(value?: string | null) {
  if (!value) return '—'
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? '—' : new Intl.DateTimeFormat('tr-TR', { dateStyle: 'medium', timeStyle: 'short', timeZone: 'Europe/Istanbul' }).format(date)
}
export function statusText(value: string) { return ({ queued: 'Sırada', running: 'Sürüyor', succeeded: 'Tamamlandı', failed: 'Başarısız', partial: 'Kısmi' } as Record<string, string>)[value] || value }
export function numberField(value: unknown) { return typeof value === 'number' ? value : '—' }
export function stringField(value: unknown) { return typeof value === 'string' ? value : '—' }

export function editorialText(value: string) { return ({ NEW: 'Yeni', IN_REVIEW: 'İncelemede', APPROVED: 'Onaylandı', REJECTED: 'Reddedildi', ARCHIVED: 'Arşivlendi' } as Record<string, string>)[value] || value }
