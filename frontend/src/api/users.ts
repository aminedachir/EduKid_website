import {api} from './client';
import type {Role,User} from './client';
import type {StatusFilter} from './hospitals';

// No create or update here: each role has its own workflow.
export type Account=User&{created_at:string};
export type Profile={institution_name?:string;address?:string|null;phone?:string|null;
  specialization?:string|null;school_cycle?:import('./children').Cycle;school_grade?:number;date_of_birth?:string|null;
  hospital?:{id:number;institution_name:string}};
export type AccountDetail=Account&{profile:Profile|null};
export type AccountList={items:Account[];page:number;per_page:number;total:number};
export type AccountQuery={q:string;status:StatusFilter;role:''|Role;page:number};

export const PER_PAGE=20;
const URL='/admin/users';

export async function listUsers({q,status,role,page}:AccountQuery,signal:AbortSignal){
  const params={page,per_page:PER_PAGE,q:q||undefined,status:status==='all'?undefined:status,role:role||undefined};
  return (await api.get<AccountList>(URL,{params,signal})).data;
}
export async function getUser(id:number,signal:AbortSignal){
  return (await api.get<AccountDetail>(`${URL}/${id}`,{signal})).data;
}
export async function setUserStatus(id:number,isActive:boolean){
  return (await api.patch<Account>(`${URL}/${id}/status`,{is_active:isActive})).data;
}
