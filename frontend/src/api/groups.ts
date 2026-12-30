import {api} from './client';
import {Cycle,levelParams} from './children';
import type {OwnChild} from './hospital';

export type Group={id:number;name:string;school_cycle:Cycle;school_grade:number;children_count:number;
  teacher:{id:number;full_name:string;is_active:boolean}};
export type GroupList={items:Group[];page:number;per_page:number;total:number};
export type GroupQuery={q:string;level:string;teacher:string;page:number};
export const PER_PAGE=20;
const URL='/hospital/groups';

export async function listGroups({q,level,teacher,page}:GroupQuery,signal:AbortSignal){
  const params={page,per_page:PER_PAGE,q:q||undefined,teacher_id:teacher||undefined,...levelParams(level)};
  return (await api.get<GroupList>(URL,{params,signal})).data;
}
// Every page, for the pickers. level is a code such as "3AP"; '' means every level.
export async function listAllGroups(level:string,signal:AbortSignal){
  const found:Group[]=[];
  for(let page=1;;page++){
    const {data}=await api.get<GroupList>(URL,{params:{page,per_page:100,...levelParams(level)},signal});
    found.push(...data.items);
    if(!data.items.length||found.length>=data.total)return found;
  }
}
export async function getGroup(id:number,signal:AbortSignal){
  return (await api.get<Group>(`${URL}/${id}`,{signal})).data;
}
export type GroupData={name:string;teacher_id:number;school_cycle:Cycle;school_grade:number};
export async function createGroup(data:GroupData){
  return (await api.post<Group>(URL,data)).data;
}
export async function updateGroup(id:number,data:GroupData){
  return (await api.put<Group>(`${URL}/${id}`,data)).data;
}
export async function deleteGroup(id:number){
  await api.delete(`${URL}/${id}`);
}
/** Adds or moves the child; null removes it from its group. */
export async function assignChild(childId:number,groupId:number|null){
  return (await api.put<OwnChild>(`/hospital/children/${childId}/group`,{group_id:groupId})).data;
}

export type OwnTeacher={id:number;full_name:string;email:string;is_active:boolean};
export async function listOwnTeachers(signal:AbortSignal){
  const found:OwnTeacher[]=[];
  for(let page=1;;page++){
    const {data}=await api.get<{items:OwnTeacher[];total:number}>('/hospital/teachers',{params:{page,per_page:100},signal});
    found.push(...data.items);
    if(!data.items.length||found.length>=data.total)
      return found.sort((a,b)=>a.full_name.localeCompare(b.full_name,'fr'));
  }
}
