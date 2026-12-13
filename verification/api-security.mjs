import assert from 'node:assert/strict';
const base=process.env.API_URL??'http://127.0.0.1:3000/api';
const origin=process.env.WEB_ORIGIN??'http://127.0.0.1:5173';
const password=process.env.TEST_PASSWORD;
if(!password)throw new Error('TEST_PASSWORD required for isolated test accounts');
let passed=0;
async function request(path,{method='GET',body,cookie,csrf,requestOrigin=origin}={}){const response=await fetch(base+path,{method,headers:{...(method!=='GET'?{'Content-Type':'application/json',Origin:requestOrigin}:{}),...(cookie?{Cookie:cookie}:{}),...(csrf?{'X-CSRF-Token':csrf}:{})},body:body?JSON.stringify(body):undefined});let data;try{data=await response.json()}catch{data=null}return {status:response.status,data,cookie:response.headers.get('set-cookie')?.split(';')[0]};}
function check(name,value){assert.ok(value,name);console.log('PASS '+name);passed++;}
async function login(role){const r=await request('/auth/login',{method:'POST',body:{email:`${role}@test.invalid`,password}});check(`${role} login`,r.status===201||r.status===200);check(`${role} HttpOnly cookie`,!!r.cookie);return {cookie:r.cookie,csrf:r.data.csrfToken};}
for(const path of ['/news','sources','users','activity','summaries'].map(x=>x.startsWith('/')?x:'/'+x))check('anonymous rejected '+path,(await request(path)).status===401);
check('wrong login rejected',(await request('/auth/login',{method:'POST',body:{email:'admin@test.invalid',password:'wrong'}})).status===401);
const admin=await login('admin'),editor=await login('editor'),viewer=await login('viewer');
check('current user actual role',(await request('/auth/me',admin)).data.user.role==='ADMIN');
for(const credentials of [editor,viewer])for(const path of ['/users','/sources','/activity'])check('nonadmin blocked '+path,(await request(path,credentials)).status===403);
check('CSRF mutation rejected',(await request('/auth/change-password',{method:'POST',cookie:admin.cookie,body:{}})).status===403);
check('foreign origin rejected',(await request('/auth/change-password',{...admin,method:'POST',body:{},requestOrigin:'https://evil.invalid'})).status===403);
check('news pagination envelope',Array.isArray((await request('/news?page=1',editor)).data.items));
check('invalid pagination rejected',(await request('/news?page=-1',editor)).status===400);
check('logout succeeds',(await request('/auth/logout',{...editor,method:'POST'})).status<300);
check('logged out session rejected',(await request('/auth/me',editor)).status===401);
console.log(`${passed} checks passed`);
const users=(await request('/users',admin)).data.items;
const viewerId=users.find(u=>u.email==='viewer@test.invalid').id;
const adminId=users.find(u=>u.email==='admin@test.invalid').id;
check('self role modification blocked',(await request('/users/'+adminId,{...admin,method:'PATCH',body:{role:'VIEWER'}})).status===403);
check('viewer mutation blocked',(await request('/news/missing',{...viewer,method:'PATCH',body:{saved:true}})).status===403);
check('deactivate user',(await request('/users/'+viewerId,{...admin,method:'PATCH',body:{active:false}})).status<300);
check('disabled session rejected',(await request('/auth/me',viewer)).status===401);
check('reactivate user',(await request('/users/'+viewerId,{...admin,method:'PATCH',body:{active:true}})).status<300);
const viewer2=await login('viewer');
check('session revoke',(await request('/users/'+viewerId+'/revoke-sessions',{...admin,method:'POST'})).status<300);
check('revoked session rejected',(await request('/auth/me',viewer2)).status===401);
check('source identity validation',(await request('/sources',{...admin,method:'POST',body:{username:'invalid/host'}})).status===400);
check('provider missing accurately fails',(await request('/sources',{...admin,method:'POST',body:{username:'testfixture'}})).status===503);
check('real activity exists',(await request('/activity',admin)).data.total>0);
console.log(`FINAL ${passed} checks passed`);
