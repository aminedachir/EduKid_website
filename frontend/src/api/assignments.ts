import {api} from './client';
import {Cycle,LEVELS} from './children';
import type {SubjectLevel} from './subjects';

export type Issue='teacher_inactive'|'hospital_inactive'|'no_hospital'|'subject_inactive'|'level_unsupported';
// What a teacher receives about their own assignment.
export type OwnAssignment={id:number;school_cycle:Cycle;school_grade:number;created_at:string;issues:Issue[];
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
export async function createAssignments(teacherId:number,subjectId:number,levels:SubjectLevel[]){
  return (await api.post<{items:Assignment[]}>(URL,{teacher_id:teacherId,subject_id:subjectId,levels})).data.items;
}
export async function updateAssignment(id:number,subjectId:number,level:SubjectLevel){
  return (await api.put<Assignment>(`${URL}/${id}`,{subject_id:subjectId,...level})).data;
}
export async function removeAssignment(id:number){await api.delete(`${URL}/${id}`)}
