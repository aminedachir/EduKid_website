import {api} from './client';
import type {Cycle} from './children';
import type {Teaching} from './teaching';
import type {AssignedHospital} from './teachers';

export type TeacherProfile={full_name:string;email:string;is_active:boolean;created_at:string;
  specialization:string|null;hospital:AssignedHospital|null}&Teaching;
// Read-only: the server takes the teacher and the hospital from the signed-in account.
export async function getTeacherProfile(signal:AbortSignal){
  return (await api.get<TeacherProfile>('/teacher/profile',{signal})).data;
}

export type TeacherChanges={full_name:string;specialization:string|null};
// Replaces both personal fields. Refused (403) without an active hospital.
export async function updateTeacherSettings(data:TeacherChanges){
  return (await api.put<TeacherProfile>('/teacher/settings',data)).data;
}

// Display only: the server applies the same rule to every teacher resource.
export const canUseResources=(profile:TeacherProfile)=>profile.hospital?.is_active===true;

// Read-only: the hospital manages groups and their children.
export type TeacherGroup={id:number;name:string;school_cycle:Cycle;school_grade:number;children_count:number};
export type TeacherChild={id:number;full_name:string;school_cycle:Cycle;school_grade:number;is_active:boolean};
export async function listTeacherGroups(signal:AbortSignal){
  return (await api.get<{items:TeacherGroup[]}>('/teacher/groups',{signal})).data.items;
}
export async function getTeacherGroup(id:number,signal:AbortSignal){
  return (await api.get<TeacherGroup&{children:TeacherChild[]}>(`/teacher/groups/${id}`,{signal})).data;
}
