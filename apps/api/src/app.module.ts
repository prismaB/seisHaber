import { Module } from '@nestjs/common';
import { APP_GUARD } from '@nestjs/core';
import { AuthenticationGuard } from './auth.guard.js';
import { ScheduleModule } from '@nestjs/schedule';
import { CollectionScheduler } from './scheduler.js';
import { AuthController } from './auth.controller.js';
import { NewsController } from './news.controller.js';
import { SourcesController } from './sources.controller.js';
import { SummariesController } from './summaries.controller.js';
import { UsersController } from './users.controller.js';
import { ActivityController } from './activity.controller.js';
import { SystemController } from './system.controller.js';
declare module 'express-session' { interface SessionData { userId:string; csrf:string; } }
@Module({imports:[ScheduleModule.forRoot()],controllers:[AuthController,NewsController,SourcesController,SummariesController,UsersController,ActivityController,SystemController],providers:[CollectionScheduler,{provide:APP_GUARD,useClass:AuthenticationGuard}]})
export class AppModule {}
