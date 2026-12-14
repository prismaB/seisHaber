import * as argon2 from 'argon2';
import { db } from './database/database.js';
async function main(){const {ADMIN_EMAIL:email,ADMIN_PASSWORD:password,ADMIN_NAME:name,ADMIN_POSITION:clubPosition}=process.env;if(!email||!password||password.length<12||!name||!clubPosition)throw Error('Set ADMIN_EMAIL, ADMIN_PASSWORD (12+ characters), ADMIN_NAME, ADMIN_POSITION');if(await db.user.count({where:{role:'ADMIN',active:true}}))throw Error('An active administrator already exists');await db.user.create({data:{email:email.toLowerCase(),passwordHash:await argon2.hash(password,{type:argon2.argon2id}),name,clubPosition,role:'ADMIN',mustChangePassword:true}});console.log('Administrator created');}
main().finally(()=>db.$disconnect());
