import {api} from './client';
import type {User} from './client';
import {fetchStatistics} from './admin';

export type Hospital={id:number;institution_name:string;address:string|null;phone:string|null;
  user:User&{email:string;created_at:string}};
export type HospitalFields={full_name:string;email:string;institution_name:string;
  address:string|null;phone:string|null};
export type StatusFilter='all'|'active'|'inactive';
export type HospitalList={items:Hospital[];page:number;per_page:number;total:number;
  children:Record<number,number>}; // hospital id -> number of children

export const PER_PAGE=20;
const URL='/admin/hospitals';

export async function listHospitals(q:string,status:StatusFilter,page:number,signal:AbortSignal):Promise<HospitalList>{
  const params={page,per_page:PER_PAGE,q:q||undefined,status:status==='all'?undefined:status};
  // Child counts come from the dashboard statistics endpoint.
  const [list,statistics]=await Promise.all([
    api.get<Omit<HospitalList,'children'>>(URL,{params,signal}),fetchStatistics(signal)]);
  return {...list.data,children:Object.fromEntries(statistics.children_by_hospital.map(row=>[row.hospital_id,row.children]))};
}
export async function getHospital(id:number,signal:AbortSignal){
  return (await api.get<Hospital>(`${URL}/${id}`,{signal})).data;
}
export async function createHospital(fields:HospitalFields&{temporary_password:string}){
  return (await api.post<Hospital>(URL,fields)).data;
}
export async function updateHospital(id:number,fields:HospitalFields){
  return (await api.put<Hospital>(`${URL}/${id}`,fields)).data;
}
export async function setHospitalStatus(id:number,isActive:boolean){
  return (await api.patch<Hospital>(`${URL}/${id}/status`,{is_active:isActive})).data;
}
