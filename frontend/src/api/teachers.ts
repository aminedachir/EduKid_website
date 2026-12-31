import {api} from './client';
import type {User} from './client';
import type {StatusFilter} from './hospitals';
import type {Teaching} from './teaching';

export type AssignedHospital={id:number;institution_name:string;is_active:boolean};
// hospital is null only for accounts created before assignments existed.
export type Teacher={id:number;specialization:string|null;hospital_id:number|null;hospital:AssignedHospital|null;
  teaching_cycle:Teaching['teaching_cycle'];teacher_category:Teaching['teacher_category'];
  teaching_subject_id:number|null;teaching_subject:Teaching['teaching_subject'];user:User&{email:string;created_at:string}};
export type TeacherFields={full_name:string;email:string;specialization:string|null;hospital_id:number;
  teaching_cycle:Teaching['teaching_cycle'];teacher_category:Teaching['teacher_category'];teaching_subject_id:number|null};
export type TeacherList={items:Teacher[];page:number;per_page:number;total:number};

export const PER_PAGE=20;
const URL='/admin/teachers';

export async function listTeachers(q:string,status:StatusFilter,page:number,signal:AbortSignal){
  const params={page,per_page:PER_PAGE,q:q||undefined,status:status==='all'?undefined:status};
  return (await api.get<TeacherList>(URL,{params,signal})).data;
}
// Every active hospital, for the assignment list (the API returns at most 100 per page).
export async function listAssignableHospitals(signal:AbortSignal){
  type Page={items:{id:number;institution_name:string}[];total:number};
  const found:AssignedHospital[]=[];
  for(let page=1;;page++){
    const {data}=await api.get<Page>('/admin/hospitals',{params:{status:'active',per_page:100,page},signal});
    found.push(...data.items.map(h=>({id:h.id,institution_name:h.institution_name,is_active:true})));
    if(!data.items.length||found.length>=data.total)break;
  }
  return found.sort((a,b)=>a.institution_name.localeCompare(b.institution_name,'fr'));
}
export async function getTeacher(id:number,signal:AbortSignal){
  return (await api.get<Teacher>(`${URL}/${id}`,{signal})).data;
}
export async function createTeacher(fields:TeacherFields&{temporary_password:string}){
  return (await api.post<Teacher>(URL,fields)).data;
}
export async function updateTeacher(id:number,fields:TeacherFields){
  return (await api.put<Teacher>(`${URL}/${id}`,fields)).data;
}
export async function setTeacherStatus(id:number,isActive:boolean){
  return (await api.patch<Teacher>(`${URL}/${id}/status`,{is_active:isActive})).data;
}
