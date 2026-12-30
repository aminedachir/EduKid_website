import {api} from './client';
import type {Cycle} from './children';
import type {StatusFilter} from './hospitals';

export type SubjectLevel={school_cycle:Cycle;school_grade:number};
export type Subject={id:number;name:string;name_key:string;description:string|null;is_active:boolean;
  levels:SubjectLevel[];created_at:string;updated_at:string};
export type SubjectData={name:string;description:string|null;levels:SubjectLevel[]};
export type SubjectList={items:Subject[];page:number;per_page:number;total:number};

export const PER_PAGE=20;
const URL='/admin/subjects';

export async function listSubjects(q:string,status:StatusFilter,page:number,signal:AbortSignal){
  const params={page,per_page:PER_PAGE,q:q||undefined,status:status==='all'?undefined:status};
  return (await api.get<SubjectList>(URL,{params,signal})).data;
}
export async function getSubject(id:number,signal:AbortSignal){
  return (await api.get<Subject>(`${URL}/${id}`,{signal})).data;
}
export async function createSubject(data:SubjectData){
  return (await api.post<Subject>(URL,data)).data;
}
export async function updateSubject(id:number,data:SubjectData){
  return (await api.put<Subject>(`${URL}/${id}`,data)).data;
}
export async function setSubjectStatus(id:number,isActive:boolean){
  return (await api.patch<Subject>(`${URL}/${id}/status`,{is_active:isActive})).data;
}
