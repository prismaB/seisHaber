import { BadRequestException, ServiceUnavailableException } from '@nestjs/common';
import { db } from './database/database.js';

export async function xRequest(path: string) {
  if (!process.env.X_BEARER_TOKEN) throw new ServiceUnavailableException('X API erişimi yapılandırılmadı.');
  if (!/^(users\/by\/username\/[A-Za-z0-9_]+|users\/[0-9]+\/tweets[?].*)$/.test(path)) throw new BadRequestException('Geçersiz sağlayıcı isteği.');
  const response = await fetch('https://api.x.com/2/' + path, {
    headers: { Authorization: `Bearer ${process.env.X_BEARER_TOKEN}` },
    signal: AbortSignal.timeout(15000),
    redirect: 'error',
  });
  if (!response.ok) throw new ServiceUnavailableException(`X API isteği başarısız (${response.status}).`);
  return response.json();
}

export async function createSource(username: string, createdBy: string, intervalMinutes = 60) {
  if (!/^[A-Za-z0-9_]{1,15}$/.test(username)) throw new BadRequestException('Geçersiz X kullanıcı adı.');
  const result = await xRequest('users/by/username/' + encodeURIComponent(username));
  const account = result.data;
  if (!account || typeof account.id !== 'string' || !/^\d{1,32}$/.test(account.id) ||
      typeof account.username !== 'string' || !/^[A-Za-z0-9_]{1,15}$/.test(account.username) ||
      typeof account.name !== 'string' || !account.name.trim() || account.name.length > 120) {
    throw new BadRequestException('X hesabı doğrulanamadı.');
  }
  return db.source.create({ data: { externalId: account.id, username: account.username, displayName: account.name,
    accountUrl: `https://x.com/${account.username}`, createdBy, intervalMinutes } });
}

export async function collect(sourceId: string) {
  const leaseUntil = new Date(Date.now() + 120000);
  const lease = await db.source.updateMany({
    where: { id: sourceId, enabled: true, OR: [{ leaseUntil: null }, { leaseUntil: { lt: new Date() } }] },
    data: { leaseUntil },
  });
  if (!lease.count) throw new BadRequestException('Kaynak kapalı veya toplama sürüyor.');
  let run: { id: string } | undefined;
  let fetched = 0;
  let inserted = 0;
  try {
    run = await db.collectionRun.create({ data: { sourceId, status: 'PROCESSING' } });
    const source = await db.source.findUniqueOrThrow({ where: { id: sourceId } });
    await db.source.update({ where: { id: sourceId }, data: { lastAttemptAt: new Date() } });
    const params = new URLSearchParams({ max_results: '100', 'tweet.fields': 'created_at,author_id' });
    if (source.cursor) params.set('since_id', source.cursor);
    let newest = source.cursor;
    for (let page = 0; page < 5; page++) {
      const result = await xRequest(`users/${source.externalId}/tweets?${params}`);
      if (result.errors || (!Array.isArray(result.data) && result.meta?.result_count !== 0)) throw new Error('Invalid provider response');
      for (const post of result.data ?? []) {
        if (typeof post.id !== 'string' || !/^\d{1,32}$/.test(post.id) || typeof post.text !== 'string' ||
            !post.text.trim() || typeof post.created_at !== 'string' || !Number.isFinite(Date.parse(post.created_at))) throw new Error('Invalid post');
        fetched++;
        const n = await db.news.createMany({ skipDuplicates: true, data: [{ externalPostId: post.id, sourceId,
          content: post.text, url: `https://x.com/${source.username}/status/${post.id}`, publishedAt: new Date(post.created_at) }] });
        inserted += n.count;
        if (!newest || BigInt(post.id) > BigInt(newest)) newest = post.id;
      }
      if (!result.meta?.next_token) break;
      if (page === 4) throw new ServiceUnavailableException('Sayfalama sınırına ulaşıldı; imleç korunuyor.');
      if (typeof result.meta.next_token !== 'string' || result.meta.next_token.length > 2048) throw new Error('Invalid pagination');
      params.set('pagination_token', result.meta.next_token);
    }
    await db.source.update({ where: { id: sourceId }, data: { cursor: newest, lastSuccessAt: new Date(), lastError: null } });
    return await db.collectionRun.update({ where: { id: run.id }, data: { status: 'COMPLETED', finishedAt: new Date(), fetchedCount: fetched, insertedCount: inserted, duplicateCount: fetched - inserted } });
  } catch {
    await db.source.update({ where: { id: sourceId }, data: { lastError: 'X toplama başarısız.' } });
    if (run) await db.collectionRun.update({ where: { id: run.id }, data: { status: 'FAILED', finishedAt: new Date(), fetchedCount: fetched, insertedCount: inserted, duplicateCount: fetched - inserted, error: 'X toplama başarısız.' } });
    throw new ServiceUnavailableException('X toplama başarısız.');
  } finally {
    await db.source.update({ where: { id: sourceId }, data: { leaseUntil: null } });
  }
}
