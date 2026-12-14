import {
  Controller,
  Get,
  Post,
  Patch,
  Param,
  Body,
  Req,
  BadRequestException,
  ForbiddenException,
} from "@nestjs/common";
import type { Request } from "express";
import * as argon2 from "argon2";
import { db } from "./database/database.js";
import { validRole } from "./security.js";
import {
  user,
  audit,
  string,
  publicUser,
  revokeUserSessions,
} from "./common.js";
@Controller("api")
export class UsersController {
  @Get("users") async users(@Req() r: Request) {
    await user(r, ["ADMIN"]);
    return {
      items: await db.user.findMany({ select: publicUser }),
      total: await db.user.count(),
    };
  }
  @Post("users") async createUser(
    @Body() b: Record<string, unknown>,
    @Req() r: Request,
  ) {
    const actor = await user(r, ["ADMIN"]);
    if (!["ADMIN", "EDITOR", "VIEWER"].includes(String(b.role)))
      throw new BadRequestException();
    const password = string(b.password, 128);
    if (password.length < 12)
      throw new BadRequestException("Parola en az 12 karakter olmalıdır.");
    const username = string(b.username, 64).toLowerCase();
    if (!/^[a-z0-9._-]+$/.test(username))
      throw new BadRequestException("Kullanıcı adı geçersiz.");
    if (await db.user.findUnique({ where: { username } }))
      throw new BadRequestException("Kullanıcı adı kullanımda.");
    const result = await db.user.create({
      data: {
        username,
        mustChangePassword: true,
        name: string(b.name, 120),
        clubPosition: string(b.clubPosition, 120),
        role: validRole(b.role),
        passwordHash: await argon2.hash(password, { type: argon2.argon2id }),
      },
      select: publicUser,
    });
    await audit(actor.id, "USER_CREATED", result.id);
    return result;
  }
  @Patch("users/:id") async patchUser(
    @Param("id") id: string,
    @Body() b: Record<string, unknown>,
    @Req() r: Request,
  ) {
    const actor = await user(r, ["ADMIN"]);
    if (id === actor.id && (b.role !== undefined || b.active !== undefined))
      throw new ForbiddenException("Kendi yetkinizi değiştiremezsiniz.");
    const result = await db.$transaction(async (tx) => {
      await tx.$queryRaw`SELECT id FROM v2_users WHERE role='ADMIN' ORDER BY id FOR UPDATE`;
      const current = await tx.user.findUniqueOrThrow({ where: { id } });
      if (
        current.role === "ADMIN" &&
        current.active &&
        (b.active === false || (b.role !== undefined && b.role !== "ADMIN")) &&
        (await tx.user.count({ where: { role: "ADMIN", active: true } })) <= 1
      )
        throw new BadRequestException("Son etkin yönetici korunmalıdır.");
      return tx.user.update({
        where: { id },
        data: {
          ...(b.name !== undefined ? { name: string(b.name, 120) } : {}),
          ...(b.clubPosition !== undefined
            ? { clubPosition: string(b.clubPosition, 120) }
            : {}),
          ...(b.role !== undefined ? { role: validRole(b.role) } : {}),
          ...(typeof b.active === "boolean" ? { active: b.active } : {}),
        },
        select: publicUser,
      });
    });
    await revokeUserSessions(id);
    await audit(actor.id, "USER_UPDATED", id);
    return result;
  }
  @Post("users/:id/revoke-sessions") async revoke(
    @Param("id") id: string,
    @Req() r: Request,
  ) {
    const actor = await user(r, ["ADMIN"]);
    await revokeUserSessions(id);
    await audit(actor.id, "SESSIONS_REVOKED", id);
    return { ok: true };
  }
}
