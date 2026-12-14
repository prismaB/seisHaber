import {
  ServiceUnavailableException,
  Controller,
  Get,
  Post,
  Patch,
  Param,
  Body,
  Req,
  BadRequestException,
} from "@nestjs/common";
import type { Request } from "express";

import { db } from "./database/database.js";
import { user, audit, string } from "./common.js";
@Controller("api")
export class SourcesController {
  @Get("sources") async sources(@Req() r: Request) {
    await user(r, ["ADMIN"]);
    return {
      items: await db.source.findMany(),
      total: await db.source.count(),
    };
  }
  @Get("collection/runs") async runs(@Req() r: Request) {
    await user(r, ["ADMIN"]);
    return {
      items: await db.collectionRun.findMany({
        orderBy: { startedAt: "desc" },
        take: 50,
      }),
      total: await db.collectionRun.count(),
    };
  }
  @Post("sources") async addSource(
    @Body() b: Record<string, unknown>,
    @Req() r: Request,
  ) {
    const u = await user(r, ["ADMIN"]);
    const interval = Number(b.intervalMinutes ?? 60);
    if (!Number.isInteger(interval) || interval < 15 || interval > 10080)
      throw new BadRequestException("Geçersiz aralık.");
    throw new ServiceUnavailableException("X erişimi kapalı.");
  }
  @Patch("sources/:id") async patchSource(
    @Param("id") id: string,
    @Body() b: Record<string, unknown>,
    @Req() r: Request,
  ) {
    const u = await user(r, ["ADMIN"]);
    const interval = Number(b.intervalMinutes);
    if (
      b.intervalMinutes !== undefined &&
      (!Number.isInteger(interval) || interval < 15 || interval > 10080)
    )
      throw new BadRequestException();
    const result = await db.source.update({
      where: { id },
      data: {
        ...(typeof b.enabled === "boolean" ? { enabled: b.enabled } : {}),
        ...(b.intervalMinutes !== undefined
          ? { intervalMinutes: interval }
          : {}),
      },
    });
    await audit(u.id, "SOURCE_UPDATED", id);
    return result;
  }
  @Post("sources/:id/collect") async collectSource(
    @Param("id") id: string,
    @Req() r: Request,
  ) {
    const u = await user(r, ["ADMIN"]);
    await audit(u.id, "COLLECTION_REQUESTED", id);
    throw new ServiceUnavailableException("X erişimi kapalı.");
  }
  @Get("collection/runs/:id") async run(
    @Param("id") id: string,
    @Req() r: Request,
  ) {
    await user(r, ["ADMIN"]);
    return db.collectionRun.findUniqueOrThrow({ where: { id } });
  }
}
