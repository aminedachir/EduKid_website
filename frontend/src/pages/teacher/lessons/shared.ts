import axios from 'axios';
import {levelCode} from '../../../api/children';
import type {TeachingTarget} from '../../../api/teaching';
import type {Lesson} from '../../../api/lessons';
import {ACTIONS,errorMessage} from '../../admin/lessons/shared';

export type TeacherAction='publish'|'archive';

export const TEACHER_ACTIONS={
  publish:{...ACTIONS.publish,explain:'La leçon passera à l’état publié. Vous ne pourrez pas la remettre en brouillon vous-même.'},
  archive:{...ACTIONS.archive,explain:'Une leçon archivée ne peut plus être modifiée ni publiée. Seul l’administrateur peut la restaurer.'}};

export const targetKey=(t:Pick<Lesson,'subject'|'school_cycle'|'school_grade'>)=>
  `${t.subject.id}:${levelCode(t.school_cycle,t.school_grade)}`;

/** What the server will accept: editing and publishing need the right to teach; archiving does not. */
export function rights(lesson:Lesson,targets:TeachingTarget[]){
  const open=lesson.status!=='archived';
  const usable=open&&targets.some(t=>targetKey(t)===targetKey(lesson));
  const actions:TeacherAction[]=[];
  if(usable&&lesson.status==='draft')actions.push('publish');
  if(open)actions.push('archive');
  return {edit:usable,actions,
    blocked:open&&!usable?'Vous ne pouvez plus enseigner cette matière à ce niveau : la leçon peut seulement être archivée.':''};
}

export function teacherError(error:unknown){
  const code=axios.isAxiosError(error)?error.response?.data?.error:undefined;
  if(code==='not_assigned')return 'Vous ne pouvez pas enseigner cette matière à ce niveau.';
  if(code==='lesson_archived')return 'Cette leçon est archivée : elle ne peut plus être modifiée.';
  return errorMessage(error);
}
