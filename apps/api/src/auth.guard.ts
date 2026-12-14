import {
  ForbiddenException,
  CanActivate,
  ExecutionContext,
  Injectable,
  UnauthorizedException,
} from "@nestjs/common";
import type { Request } from "express";
import { db } from "./database/database.js";
@Injectable()
export class AuthenticationGuard implements CanActivate {
  async canActivate(context: ExecutionContext) {
    const request = context.switchToHttp().getRequest<Request>();
    if (["/api/health", "/api/auth/login"].includes(request.path)) return true;
    const record = request.session.userId
      ? await db.user.findUnique({
          where: { id: request.session.userId },
          select: { active: true, mustChangePassword: true },
        })
      : null;
    if (!record?.active) throw new UnauthorizedException("Oturum gerekli.");
    if (
      record.mustChangePassword &&
      ![
        "/api/auth/me",
        "/api/auth/change-password",
        "/api/auth/logout",
      ].includes(request.path)
    )
      throw new ForbiddenException("Önce parolanızı değiştirin.");
    return true;
  }
}
