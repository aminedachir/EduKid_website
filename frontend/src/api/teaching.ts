import {api} from './client';
import type {Cycle} from './children';

export type TeacherCategory='GENERAL'|'FRENCH'|'ENGLISH';
// The cycle and category are empty only for accounts created before they existed.
export type Teaching={teaching_cycle:Cycle|null;teacher_category:TeacherCategory|null;
  teaching_subject_id:number|null;teaching_subject:{id:number;name:string}|null};
// A subject and level the server currently lets the teacher write lessons for.
export type TeachingTarget={subject:{id:number;name:string};school_cycle:Cycle;school_grade:number};

export const TEACHING_CYCLES:Record<Cycle,string>={PRIMAIRE:'Primaire',CEM:'Moyen',LYCEE:'Secondaire'};
export const CATEGORIES:Record<TeacherCategory,string>={GENERAL:'Général (hors français et anglais)',
  FRENCH:'Français (3AP à 5AP)',ENGLISH:'Anglais (3AP à 5AP)'};

export function teachingLabel({teaching_cycle,teacher_category,teaching_subject}:Teaching){
  if(!teaching_cycle)return 'À compléter';
  const detail=teaching_cycle==='PRIMAIRE'
    ?teacher_category&&{GENERAL:'Général',FRENCH:'Français',ENGLISH:'Anglais'}[teacher_category]
    :teaching_subject?.name;
  return `${TEACHING_CYCLES[teaching_cycle]} : ${detail??'à compléter'}`;
}

export async function listOwnTargets(signal:AbortSignal){
  return (await api.get<{items:TeachingTarget[]}>('/teacher/teaching-targets',{signal})).data.items;
}
export async function listTeacherTargets(teacherId:number,signal:AbortSignal){
  return (await api.get<{items:TeachingTarget[]}>(`/admin/teachers/${teacherId}/teaching-targets`,{signal})).data.items;
}
