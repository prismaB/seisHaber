export type User={id:string;name:string;email:string|null;username:string|null;mustChangePassword:boolean;clubPosition:string;role:'ADMIN'|'EDITOR'|'VIEWER';active:boolean};
export type RecordItem={id:string;[key:string]:unknown};
export let csrfToken='';
export async function api<T>(path:string,method='GET',body?:unknown):Promise<T>{
 const response=await fetch('/api/'+path,{method,credentials:'same-origin',headers:{'Content-Type':'application/json','X-CSRF-Token':csrfToken},body:body?JSON.stringify(body):undefined});
 const data=await response.json().catch(()=>({}));
 if(!response.ok)throw new Error(typeof data.message==='string'?data.message:'İşlem tamamlanamadı. Lütfen yeniden deneyin.');
 if(data.csrfToken)csrfToken=data.csrfToken;
 return data as T;
}
export const date=(value:unknown)=>value?new Intl.DateTimeFormat('tr-TR',{dateStyle:'medium',timeStyle:'short',timeZone:'Europe/Istanbul'}).format(new Date(String(value))):'—';
export const text=(value:unknown)=>typeof value==='string'?value:'';
export const label=(value:unknown)=>({ADMIN:'Yönetici',EDITOR:'Editör',VIEWER:'Görüntüleyici',NEW:'Yeni',IN_REVIEW:'İnceleniyor',SUMMARIZED:'Özetlendi',ARCHIVED:'Arşivlendi',COMPLETED:'Tamamlandı',FAILED:'Başarısız',PROCESSING:'İşleniyor',PENDING:'Bekliyor'}[String(value)]??text(value));
