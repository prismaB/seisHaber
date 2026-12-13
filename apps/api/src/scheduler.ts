import { Injectable } from '@nestjs/common';
import { Interval } from '@nestjs/schedule';
import { db } from './database/database.js';
import { collect } from './collector.js';
@Injectable()
export class CollectionScheduler {
 private running=false;
 @Interval(60000) async tick(){if(this.running||!process.env.X_BEARER_TOKEN)return;this.running=true;try{const sources=await db.source.findMany({where:{enabled:true}});for(const source of sources){if(source.lastAttemptAt&&Date.now()-source.lastAttemptAt.getTime()<source.intervalMinutes*60000)continue;try{await collect(source.id);}catch{/* Failure is persisted by collector. */}}}finally{this.running=false;}}
}
