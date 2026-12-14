import { SaxesParser } from "saxes";
import { createHash } from "node:crypto";
import { db } from "./database/database.js";

export const arsId = "rss:arstechnica";
const feed = "https://arstechnica.com/feed/";

export function articles(xml: string, sourceId: string) {
  const parser = new SaxesParser();
  let item: Record<string, string> | undefined;
  const stack: string[] = [];
  parser.on("doctype", () => {
    throw Error("Unexpected DTD");
  });
  parser.on("opentag", ({ name }) => {
    stack.push(name);
    if (stack.join("/") === "rss/channel/item") item = {};
  });
  function append(value: string) {
    const key = stack[3];
    if (
      item &&
      stack.length === 4 &&
      ["title", "description", "link", "pubDate", "guid"].includes(key)
    )
      item[key] = (item[key] ?? "") + value;
  }
  parser.on("text", append);
  parser.on("cdata", append);
  const parsed: {
    title: string;
    content: string;
    url: string;
    publishedAt: Date;
    externalPostId: string;
    sourceId: string;
  }[] = [];
  parser.on("closetag", () => {
    if (stack.pop() !== "item" || !item) return;
    const url = new URL(item.link.trim());
    const publishedAt = new Date(item.pubDate);
    if (
      url.origin !== "https://arstechnica.com" ||
      !item.title?.trim() ||
      isNaN(+publishedAt)
    )
      throw Error("Invalid RSS item");
    parsed.push({
      sourceId,
      title: item.title.trim(),
      content: (item.description ?? "").replace(/<[^>]*>/g, "").trim(),
      url: url.href,
      publishedAt,
      externalPostId:
        "ars:" +
        createHash("sha256")
          .update(item.guid?.trim() || url.href)
          .digest("hex")
          .slice(0, 28),
    });
    item = undefined;
  });
  parser.write(xml).close();
  if (!parsed.length) throw Error("Empty feed");
  return parsed;
}

export async function collectArs(manual = false) {
  const source = await db.source.upsert({
    where: { externalId: arsId },
    update: {},
    create: {
      externalId: arsId,
      username: "arstechnica",
      displayName: "Ars Technica",
      accountUrl: "https://arstechnica.com",
    },
  });
  const now = new Date();
  const lease = await db.source.updateMany({
    where: {
      id: source.id,
      enabled: true,
      AND: [
        { OR: [{ leaseUntil: null }, { leaseUntil: { lt: now } }] },
        manual
          ? {}
          : {
              OR: [
                { lastAttemptAt: null },
                { lastAttemptAt: { lt: new Date(+now - 3600000) } },
              ],
            },
      ],
    },
    data: { leaseUntil: new Date(+now + 120000), lastAttemptAt: now },
  });
  if (!lease.count) return;
  try {
    const run = await db.collectionRun.create({
      data: { sourceId: source.id, status: "PROCESSING" },
    });
    try {
      const response = await fetch(feed, {
        redirect: "error",
        signal: AbortSignal.timeout(15000),
      });
      if (!response.ok) throw Error("RSS HTTP " + response.status);
      const data = articles(await response.text(), source.id);
      return await db.$transaction(async (tx) => {
        const { count } = await tx.news.createMany({
          data,
          skipDuplicates: true,
        });
        await tx.source.update({
          where: { id: source.id },
          data: { lastSuccessAt: new Date(), lastError: null },
        });
        return tx.collectionRun.update({
          where: { id: run.id },
          data: {
            status: "COMPLETED",
            finishedAt: new Date(),
            fetchedCount: data.length,
            insertedCount: count,
            duplicateCount: data.length - count,
          },
        });
      });
    } catch (error) {
      const message = "Ars Technica akışı alınamadı.";
      await db.collectionRun.update({
        where: { id: run.id },
        data: { status: "FAILED", finishedAt: new Date(), error: message },
      });
      await db.source.update({
        where: { id: source.id },
        data: { lastError: message },
      });
      throw error;
    }
  } finally {
    await db.source.update({
      where: { id: source.id },
      data: { leaseUntil: null },
    });
  }
}
