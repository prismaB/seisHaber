import { BadRequestException } from '@nestjs/common';
export function text(value:unknown,max=200){if(typeof value!=='string'||!value.trim()||value.length>max)throw new BadRequestException('Geçersiz alan.');return value.trim();}
export function pagination(query:Record<string,unknown>){const page=Number(query.page??1),pageSize=Number(query.pageSize??25);if(!Number.isInteger(page)||page<1||page>100000||!Number.isInteger(pageSize)||pageSize<1||pageSize>100)throw new BadRequestException('Geçersiz sayfalama.');return {page,pageSize,skip:(page-1)*pageSize};}
export function validRole(value:unknown){if(!['ADMIN','EDITOR','VIEWER'].includes(String(value)))throw new BadRequestException('Geçersiz rol.');return value as 'ADMIN'|'EDITOR'|'VIEWER';}
