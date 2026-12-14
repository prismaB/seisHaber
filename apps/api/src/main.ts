import 'reflect-metadata';
import { NestFactory } from '@nestjs/core';
import session from 'express-session';
import helmet from 'helmet';
import { AppModule } from './app.module.js';
import { db } from './database/database.js';
class Store extends session.Store {
 get(id:string,cb:(e:unknown,s?:session.SessionData|null)=>void){void db.session.findUnique({where:{id}}).then(s=>cb(null,s&&s.expiresAt>new Date()?JSON.parse(s.data):null)).catch(cb);}
 set(id:string,s:session.SessionData,cb?:(e?:unknown)=>void){const data={data:JSON.stringify(s),expiresAt:new Date(s.cookie.expires??Date.now()+28800000)};void db.session.upsert({where:{id},create:{id,...data},update:data}).then(()=>cb?.()).catch(e=>cb?.(e));}
 destroy(id:string,cb?:(e?:unknown)=>void){void db.session.deleteMany({where:{id}}).then(()=>cb?.()).catch(e=>cb?.(e));}
}
async function bootstrap(){
 const secret=process.env.SESSION_SECRET;if(!secret||secret.length<32)throw new Error('SESSION_SECRET must contain at least 32 characters');
 const trustProxy=process.env.TRUST_PROXY??'false';
 if(!['true','false'].includes(trustProxy))throw new Error('TRUST_PROXY must be true or false');
 const app=await NestFactory.create(AppModule);
 if(trustProxy==='true')app.getHttpAdapter().getInstance().set('trust proxy',1);
 app.use(helmet());
 app.use((req:any,res:any,next:()=>void)=>{
  const started=Date.now();
  res.on('finish',()=>console.info(JSON.stringify({timestamp:new Date().toISOString(),method:req.method,path:req.path,status:res.statusCode,durationMs:Date.now()-started})));
  next();
 });
 const attempts=new Map<string,{count:number,until:number}>();
 app.use((req:any,res:any,next:()=>void)=>{if(req.path==='/api/auth/login'){const key=req.ip??'unknown',now=Date.now();let entry=attempts.get(key);if(!entry||entry.until<now){entry={count:0,until:now+900000};attempts.set(key,entry);}if(++entry.count>20)return res.status(429).json({message:'Çok fazla giriş denemesi. Daha sonra tekrar deneyin.'});if(attempts.size>10000)for(const [k,v] of attempts)if(v.until<now)attempts.delete(k);}next();});
 app.use(session({secret,store:new Store(),resave:false,saveUninitialized:false,cookie:{httpOnly:true,secure:process.env.NODE_ENV==='production',sameSite:'strict',maxAge:28800000}}));
 app.use((req:any,res:any,next:()=>void)=>{if(!['GET','HEAD','OPTIONS'].includes(req.method)){if(req.headers.origin!==process.env.WEB_ORIGIN)return res.status(403).json({message:'İstek kaynağı geçersiz.'});if(req.path!=='/api/auth/login'&&(!req.session.csrf||req.headers['x-csrf-token']!==req.session.csrf))return res.status(403).json({message:'Güvenlik doğrulaması geçersiz.'});}next();});
 await app.listen(Number(process.env.PORT??3000),process.env.HOST??'127.0.0.1');
}
void bootstrap();
