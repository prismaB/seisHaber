import type { Request } from "express";
import {
  UnauthorizedException,
  ForbiddenException,
  BadRequestException,
} from "@nestjs/common";
import { db } from "./database/database.js";
export const publicUser = {
  id: true,
  email: true,
  username: true,
  mustChangePassword: true,
  name: true,
  clubPosition: true,
  role: true,
  active: true,
  createdAt: true,
} as const;
export async function user(
  req: Request,
  roles = ["ADMIN", "EDITOR", "VIEWER"],
) {
  const u = req.session.userId
    ? await db.user.findUnique({
        where: { id: req.session.userId },
        select: publicUser,
      })
    : null;
  if (!u?.active) throw new UnauthorizedException("Oturum gerekli.");
  if (!roles.includes(u.role)) throw new ForbiddenException("Yetkiniz yok.");
  return u;
}
export async function audit(userId: string, action: string, targetId?: string) {
  await db.activity.create({ data: { userId, action, targetId } });
}
export function string(v: unknown, max = 200) {
  if (typeof v !== "string" || !v.trim() || v.length > max)
    throw new BadRequestException("Geçersiz alan.");
  return v.trim();
}
export async function revokeUserSessions(userId: string) {
  await db.$executeRaw`DELETE FROM v2_sessions WHERE JSON_UNQUOTE(JSON_EXTRACT(data, '$.userId')) = ${userId}`;
}
