import {
  Controller,
  Post,
  Get,
  Body,
  Req,
  UnauthorizedException,
  BadRequestException,
} from "@nestjs/common";
import type { Request } from "express";
import * as argon2 from "argon2";
import { randomBytes } from "node:crypto";
import { db } from "./database/database.js";
import { user, audit, string, revokeUserSessions } from "./common.js";
@Controller("api")
export class AuthController {
  @Post("auth/login") async login(
    @Body() b: Record<string, unknown>,
    @Req() r: Request,
  ) {
    const login = string(b.username ?? b.email).toLowerCase();
    const u = await db.user.findUnique({
      where: login.includes("@") ? { email: login } : { username: login },
    });
    if (
      !u?.active ||
      typeof b.password !== "string" ||
      !(await argon2.verify(u.passwordHash, b.password))
    )
      throw new UnauthorizedException("E-posta veya parola hatalı.");
    await new Promise<void>((ok, no) =>
      r.session.regenerate((e) => (e ? no(e) : ok())),
    );
    r.session.userId = u.id;
    r.session.csrf = randomBytes(32).toString("hex");
    await audit(u.id, "LOGIN");
    return { user: await user(r), csrfToken: r.session.csrf };
  }
  @Get("auth/me") async me(@Req() r: Request) {
    return { user: await user(r), csrfToken: r.session.csrf };
  }
  @Post("auth/logout") async logout(@Req() r: Request) {
    const u = await user(r);
    await audit(u.id, "LOGOUT");
    await new Promise<void>((ok, no) =>
      r.session.destroy((e) => (e ? no(e) : ok())),
    );
    return { ok: true };
  }
  @Post("auth/change-password") async password(
    @Body() b: Record<string, unknown>,
    @Req() r: Request,
  ) {
    const u = await user(r);
    const record = await db.user.findUniqueOrThrow({ where: { id: u.id } });
    if (
      typeof b.currentPassword !== "string" ||
      !(await argon2.verify(record.passwordHash, b.currentPassword))
    )
      throw new BadRequestException("Mevcut parola hatalı.");
    const next = string(b.newPassword, 128);
    if (next === b.currentPassword)
      throw new BadRequestException("Yeni parola farklı olmalıdır.");
    if (next.length < 12)
      throw new BadRequestException("Parola en az 12 karakter olmalıdır.");
    await db.user.update({
      where: { id: u.id },
      data: {
        mustChangePassword: false,
        passwordHash: await argon2.hash(next, { type: argon2.argon2id }),
      },
    });
    await audit(u.id, "PASSWORD_CHANGED");
    await revokeUserSessions(u.id);
    await new Promise<void>((ok, no) =>
      r.session.destroy((e) => (e ? no(e) : ok())),
    );
    return { ok: true };
  }
}
