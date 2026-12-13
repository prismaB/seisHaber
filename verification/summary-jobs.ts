import assert from 'node:assert/strict';
import { db } from '../apps/api/src/database/database.js';
import { processSummary } from '../apps/api/src/summaries.js';
async function main(){
 const news=await db.news.findFirstOrThrow({where:{externalPostId:'99999901'}});
 const user=await db.user.findUniqueOrThrow({where:{email:'admin@test.invalid'}});
 const completed=await db.summarizationJob.create({data:{newsId:news.id,createdBy:user.id,activeKey:news.id}});
 await assert.rejects(()=>db.summarizationJob.create({data:{newsId:news.id,createdBy:user.id,activeKey:news.id}}));
 await processSummary(completed.id,{summarize:async()=>({title:'TEST FIXTURE completed',body:'Deterministic test only.',provider:'test-fixture',version:'1'})});
 assert.equal((await db.summarizationJob.findUniqueOrThrow({where:{id:completed.id}})).status,'COMPLETED');
 const previous=await db.summary.count({where:{newsId:news.id}});
 const failed=await db.summarizationJob.create({data:{newsId:news.id,createdBy:user.id,activeKey:news.id}});
 await processSummary(failed.id,{summarize:async()=>{throw Error('Fixture failure')}});
 assert.equal((await db.summarizationJob.findUniqueOrThrow({where:{id:failed.id}})).status,'FAILED');
 assert.equal(await db.summary.count({where:{newsId:news.id}}),previous);
 console.log('PASS persistent summary completion, failure, duplicate active job, previous-result preservation');
 await db.$disconnect();
}
void main();
