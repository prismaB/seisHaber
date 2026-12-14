import { Controller,Get,Req,ServiceUnavailableException } from '@nestjs/common';
import type { Request } from 'express';
import { db } from './database/database.js';
import { user } from './common.js';
import { openApiDocument } from './openapi.js';
@Controller('api')
export class SystemController {
 @Get('openapi.json') async openapi(@Req() r:Request){await user(r,['ADMIN']);return openApiDocument;}
 @Get('health') async health(){try{await db.$queryRaw`SELECT 1`;return {status:'ok'};}catch{throw new ServiceUnavailableException('Veritabanı kullanılamıyor.');}}
 @Get('settings') async settings(@Req() r:Request){await user(r);return {xConfigured:false,summarizationAvailable:false,summarizationReason:'Uygun özetleme sağlayıcısı yapılandırılmadı.'};}
}
