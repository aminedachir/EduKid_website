import {api} from './client';
import {Cycle,levelParams} from './children';
import type {Role,User} from './client';
import type {StatusFilter} from './hospitals';
import type {Teaching} from './teaching';

export type OwnChild={id:number;school_cycle:Cycle;school_grade:number;date_of_birth:string|null;
  guardian_consent_at:string|null;group:{id:number;name:string}|null;
  user:User&{username:string;created_at:string}};
export type OwnChildList={items:OwnChild[];page:number;per_page:number;total:number};
// group: '' every child, 'none' unassigned, otherwise a group id.
export type OwnChildQuery={q:string;status:StatusFilter;level:string;group:string;page:number};
export const PER_PAGE=20;

export async function listOwnChildren({q,status,level,group,page}:OwnChildQuery,signal:AbortSignal){
  const params={page,per_page:PER_PAGE,q:q||undefined,status:status==='all'?undefined:status,...levelParams(level),
    group:group==='none'?'none':undefined,group_id:group&&group!=='none'?group:undefined};
  return (await api.get<OwnChildList>('/hospital/children',{params,signal})).data;
}
export async function getOwnChild(id:number,signal:AbortSignal){
  return (await api.get<OwnChild>(`/hospital/children/${id}`,{signal})).data;
}
export async function setOwnChildStatus(id:number,isActive:boolean){
  return (await api.patch<OwnChild>(`/hospital/children/${id}/status`,{is_active:isActive})).data;
}

// PUT replaces every editable field, so all of them are sent. Hospital, role and consent cannot be.
export type ChildChanges={full_name:string;username:string;school_cycle:Cycle;school_grade:number;date_of_birth:string|null};
export async function updateOwnChild(id:number,data:ChildChanges){
  return (await api.put<OwnChild>(`/hospital/children/${id}`,data)).data;
}

export type NewChild={full_name:string;username:string;temporary_password:string;
  school_cycle:Cycle;school_grade:number;date_of_birth:string|null;guardian_consent:boolean};
// No hospital here: the server takes it from the signed-in account.
export async function registerChild(data:NewChild){
  return (await api.post<OwnChild>('/hospital/children',data)).data;
}

export type HospitalIdentity={id:number;institution_name:string};

export type HospitalStatistics={total_children:number;
  accounts:{active:number;inactive:number};children_by_grade:{school_cycle:Cycle;grade:number;children:number}[]};

export async function getHospitalStatistics(signal:AbortSignal){
  return (await api.get<HospitalStatistics>('/hospital/statistics',{signal})).data;
}
export async function getHospitalProfile(signal:AbortSignal){
  return (await api.get<HospitalIdentity>('/hospital/profile',{signal})).data;
}

export type HospitalChanges={institution_name:string;full_name:string;address:string|null;phone:string|null};
export type HospitalSettings=HospitalChanges&{id:number;email:string;role:Role;is_active:boolean;created_at:string};
export async function getHospitalSettings(signal:AbortSignal){
  return (await api.get<HospitalSettings>('/hospital/settings',{signal})).data;
}
// PUT replaces every editable field. Email, role, status and ids are refused by the server.
export async function updateHospitalSettings(data:HospitalChanges){
  return (await api.put<HospitalSettings>('/hospital/settings',data)).data;
}

export type HospitalTeacher={id:number;full_name:string;email:string;specialization:string|null;is_active:boolean}&Teaching;
export async function listHospitalTeachers(q:string,status:'all'|'active'|'inactive',page:number,perPage:number,signal:AbortSignal){
  const params={q:q||undefined,status:status==='all'?undefined:status,page,per_page:perPage};
  return (await api.get<{items:HospitalTeacher[];page:number;total:number}>('/hospital/teachers',{params,signal})).data;
}
