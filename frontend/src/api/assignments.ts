import {api} from './client';
import {Cycle,LEVELS} from './children';

export type Issue='teacher_inactive'|'hospital_inactive'|'no_hospital'|'subject_inactive'|'level_unsupported';
// Derived by the server from the teacher's groups: one subject at one level they may teach.
export type OwnAssignment={id:string;school_cycle:Cycle;school_grade:number;issues:Issue[];
  subject:{id:number;name:string;is_active:boolean}};
// The administrator and hospitals also receive who teaches.
export type Assignment=OwnAssignment&{teacher:{id:number;full_name:string;is_active:boolean};
  hospital:{id:number;institution_name:string;is_active:boolean}|null};
export type AssignmentList={items:Assignment[];page:number;per_page:number;total:number};
// level: '' (all), a cycle such as 'CEM', or a level code such as '3AP'.
export type AssignmentQuery={q?:string;teacherId?:number;subjectId?:string;level?:string;page?:number;perPage?:number};

export const PER_PAGE=20;
const URL='/admin/assignments';

function params({q,teacherId,subjectId,level,page=1,perPage=PER_PAGE}:AssignmentQuery){
  const exact=LEVELS.find(item=>item.code===level);
  return {q:q||undefined,teacher_id:teacherId,subject_id:subjectId||undefined,
    cycle:exact?.cycle??(level||undefined),grade:exact?.grade,page,per_page:perPage};
}
export async function listAssignments(query:AssignmentQuery,signal:AbortSignal){
  return (await api.get<AssignmentList>(URL,{params:params(query),signal})).data;
}
export async function listHospitalAssignments(query:AssignmentQuery,signal:AbortSignal){
  return (await api.get<AssignmentList>('/hospital/assignments',{params:params(query),signal})).data;
}
export async function listOwnAssignments(signal:AbortSignal){
  return (await api.get<{items:OwnAssignment[]}>('/teacher/assignments',{signal})).data.items;
}
// Every page, for the pickers.
export async function listTeacherTargets(teacherId:number,signal:AbortSignal){
  const found:Assignment[]=[];
  for(let page=1;;page++){
    const data=await listAssignments({teacherId,page,perPage:100},signal);
    found.push(...data.items);
    if(!data.items.length||found.length>=data.total)return found;
  }
}
