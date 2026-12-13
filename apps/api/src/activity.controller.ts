import { Controller,Get,Req } from '@nestjs/common';
import type { Request } from 'express';
import { db } from './database/database.js';
import { user } from './common.js';
@Controller('api')
export class ActivityController {
 @Get('activity') async activity(@Req() r:Request){await user(r,['ADMIN']);return {items:await db.activity.findMany({orderBy:{createdAt:'desc'},take:50}),total:await db.activity.count()};}
}
