import {api} from './client';
import {Cycle,levelParams} from './children';

export type LessonStatus='draft'|'published'|'archived';
export type LessonAction='publish'|'unpublish'|'archive'|'restore';
export type LessonFormat='text'|'pdf'|'video';
export const FORMATS:Record<LessonFormat,string>={text:'Texte rédigé',pdf:'Document PDF',video:'Vidéo externe'};
// content_format is null for lessons without a chosen format.
export type Lesson={content_format:LessonFormat|null;id:number;title:string;description:string|null;status:LessonStatus;display_order:number;
  subject:{id:number;name:string};school_cycle:Cycle;school_grade:number;
  teacher:{id:number;full_name:string};
  hospital:{id:number;institution_name:string}|null; // the teacher's current hospital
  created_at:string;updated_at:string};
export type LessonData={title:string;description:string|null;subject_id:number;school_cycle:Cycle;
  school_grade:number;display_order:number;content_format?:LessonFormat}; // omitted: unchanged
export type LessonList={items:Lesson[];page:number;per_page:number;total:number};
export type LessonQuery={q:string;teacher:string;subject:string;level:string;status:''|LessonStatus;
  hospital:string;page:number};
export type LessonCounts={total:number;draft:number;published:number;archived:number};
export type LessonStatistics={totals:LessonCounts;
  groups:(LessonCounts&{subject:{id:number;name:string};school_cycle:Cycle;school_grade:number})[]};
export type Choice={id:number;name:string};

export const PER_PAGE=20;
const URL='/admin/lessons';

export async function listLessons(query:LessonQuery,signal:AbortSignal){
  const {q,teacher,subject,level,status,hospital,page}=query;
  const params={page,per_page:PER_PAGE,q:q||undefined,status:status||undefined,teacher_id:teacher||undefined,
    subject_id:subject||undefined,hospital_id:hospital||undefined,...levelParams(level)};
  return (await api.get<LessonList>(URL,{params,signal})).data;
}
export async function getLessonStatistics(signal:AbortSignal){
  return (await api.get<LessonStatistics>(`${URL}/statistics`,{signal})).data;
}
export async function getLesson(id:number,signal:AbortSignal){
  return (await api.get<Lesson>(`${URL}/${id}`,{signal})).data;
}
export async function updateLesson(id:number,data:LessonData){
  return (await api.put<Lesson>(`${URL}/${id}`,data)).data;
}
export async function changeLessonStatus(id:number,action:LessonAction){
  return (await api.post<Lesson>(`${URL}/${id}/${action}`)).data;
}

// Every record of a paginated list, active or not: old lessons may belong to a deactivated one.
async function every<T>(url:string,signal:AbortSignal){
  const found:T[]=[];
  for(let page=1;;page++){
    const {data}=await api.get<{items:T[];total:number}>(url,{params:{page,per_page:100},signal});
    found.push(...data.items);
    if(!data.items.length||found.length>=data.total)return found;
  }
}
const byName=(list:Choice[])=>list.sort((a,b)=>a.name.localeCompare(b.name,'fr'));

export async function getLessonFilterChoices(signal:AbortSignal){
  const [teachers,subjects,hospitals]=await Promise.all([
    every<{id:number;user:{full_name:string}}>('/admin/teachers',signal),
    every<{id:number;name:string}>('/admin/subjects',signal),
    every<{id:number;institution_name:string}>('/admin/hospitals',signal)]);
  return {
    teachers:byName(teachers.map(t=>({id:t.id,name:t.user.full_name}))),
    subjects:byName(subjects.map(s=>({id:s.id,name:s.name}))),
    hospitals:byName(hospitals.map(h=>({id:h.id,name:h.institution_name})))};
}

// --- teacher: the server scopes every route to the signed-in account ----------

const OWN_URL='/teacher/lessons';
export type OwnLessonQuery=Pick<LessonQuery,'q'|'subject'|'level'|'status'|'page'>;

export async function listOwnLessons({q,subject,level,status,page}:OwnLessonQuery,signal:AbortSignal){
  const params={page,per_page:PER_PAGE,q:q||undefined,status:status||undefined,
    subject_id:subject||undefined,...levelParams(level)};
  return (await api.get<LessonList>(OWN_URL,{params,signal})).data;
}
// Subjects of existing lessons, including ones the teacher is no longer assigned to.
export async function listOwnLessonSubjects(signal:AbortSignal){
  return (await every<Lesson>(OWN_URL,signal)).map(lesson=>lesson.subject);
}
export async function getOwnLesson(id:number,signal:AbortSignal){
  return (await api.get<Lesson>(`${OWN_URL}/${id}`,{signal})).data;
}
// display_order null puts a new lesson after the others of the same subject and level.
export async function createOwnLesson(data:Omit<LessonData,'display_order'>&{display_order:number|null}){
  return (await api.post<Lesson>(OWN_URL,data)).data;
}
export async function updateOwnLesson(id:number,data:LessonData){
  return (await api.put<Lesson>(`${OWN_URL}/${id}`,data)).data;
}
export async function changeOwnLessonStatus(id:number,action:'publish'|'archive'){
  return (await api.post<Lesson>(`${OWN_URL}/${id}/${action}`)).data;
}
