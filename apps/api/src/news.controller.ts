import { arsId } from "./ars.js";
import {
  Controller,
  Get,
  Post,
  Patch,
  Param,
  Body,
  Req,
  BadRequestException,
  ServiceUnavailableException,
} from "@nestjs/common";
import type { Request } from "express";
import { db } from "./database/database.js";
import { pagination } from "./security.js";
import { user, audit, string } from "./common.js";
@Controller("api")
export class NewsController {
  @Get("news") async news(@Req() r: Request) {
    await user(r);
    const { page, pageSize } = pagination(r.query);
    const where = {
      source: { externalId: arsId },
      ...(r.query.search
        ? {
            OR: [
              { title: { contains: string(r.query.search) } },
              { content: { contains: string(r.query.search) } },
            ],
          }
        : {}),
      ...(r.query.sourceId ? { sourceId: string(r.query.sourceId) } : {}),
      ...(r.query.status ? { status: string(r.query.status) } : {}),
      ...(r.query.saved === "true" ? { saved: true } : {}),
    };
    const [items, total] = await Promise.all([
      db.news.findMany({
        where,
        include: { source: true },
        orderBy: { publishedAt: "desc" },
        skip: (page - 1) * pageSize,
        take: pageSize,
      }),
      db.news.count({ where }),
    ]);
    return { items, total, page, pageSize };
  }
  @Get("news/:id") async detail(@Param("id") id: string, @Req() r: Request) {
    await user(r);
    return db.news.findUniqueOrThrow({
      where: { id },
      include: { source: true, summaries: true },
    });
  }
  @Patch("news/:id") async editNews(
    @Param("id") id: string,
    @Body() b: Record<string, unknown>,
    @Req() r: Request,
  ) {
    const u = await user(r, ["ADMIN", "EDITOR"]);
    if (
      b.status &&
      !["NEW", "IN_REVIEW", "SUMMARIZED", "ARCHIVED"].includes(String(b.status))
    )
      throw new BadRequestException();
    const result = await db.news.update({
      where: { id },
      data: {
        ...(typeof b.saved === "boolean" ? { saved: b.saved } : {}),
        ...(b.status ? { status: String(b.status) } : {}),
      },
    });
    await audit(u.id, "NEWS_UPDATED", id);
    return result;
  }
  @Post("news/:id/summarize") async summarize(@Req() r: Request) {
    await user(r, ["ADMIN", "EDITOR"]);
    throw new ServiceUnavailableException(
      "Uygun özetleme sağlayıcısı yapılandırılmadı.",
    );
  }
}
