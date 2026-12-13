import { Controller,Get,Patch,Param,Body,Req } from '@nestjs/common';
import type { Request } from 'express';
import { db } from './database/database.js';
import { user,audit,string } from './common.js';
@Controller('api')
export class SummariesController {
 @Get('summaries') async summaries(@Req() r:Request){await user(r);return {items:await db.summary.findMany({include:{news:{include:{source:true}}},take:25}),total:await db.summary.count(),page:1,pageSize:25};}
 @Patch('summaries/:id') async editSummary(@Param('id') id:string,@Body() b:Record<string,unknown>,@Req() r:Request){const u=await user(r,['ADMIN','EDITOR']);const result=await db.summary.update({where:{id},data:{editedTitle:string(b.editedTitle,500),editedBody:string(b.editedBody,10000)}});await audit(u.id,'SUMMARY_EDITED',id);return result;}
 @Get('summaries/:id') async summary(@Param('id') id:string,@Req() r:Request){await user(r);return db.summary.findUniqueOrThrow({where:{id},include:{news:{include:{source:true}}}});}
 @Get('summarization-jobs/:id') async job(@Param('id') id:string,@Req() r:Request){await user(r);return db.summarizationJob.findUniqueOrThrow({where:{id}});}
}
