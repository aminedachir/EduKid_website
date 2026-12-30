import axios from 'axios';
import {levelCode} from '../../../api/children';
import type {OwnAssignment} from '../../../api/assignments';
import type {Lesson} from '../../../api/lessons';
import {ACTIONS,errorMessage} from '../../admin/lessons/shared';

export type TeacherAction='publish'|'archive';

export const TEACHER_ACTIONS={
  publish:{...ACTIONS.publish,explain:'La leçon passera à l’état publié. Vous ne pourrez pas la remettre en brouillon vous-même.'},
  archive:{...ACTIONS.archive,explain:'Une leçon archivée ne peut plus être modifiée ni publiée. Seul l’administrateur peut la restaurer.'}};

export const targetKey=(t:Pick<Lesson,'subject'|'school_cycle'|'school_grade'>)=>
  `${t.subject.id}:${levelCode(t.school_cycle,t.school_grade)}`;

/** What the server will accept: editing and publishing need a usable assignment, archiving any assignment. */
export function rights(lesson:Lesson,assignments:OwnAssignment[]){
  const own=assignments.find(a=>targetKey(a)===targetKey(lesson));
  const open=lesson.status!=='archived';
  const usable=open&&!!own&&!own.issues.length;
  const actions:TeacherAction[]=[];
  if(usable&&lesson.status==='draft')actions.push('publish');
  if(open&&own)actions.push('archive');
  return {edit:usable,actions,
    blocked:!open?'':!own?'Vous n’êtes plus affecté à cette matière et à ce niveau : la leçon est en lecture seule.'
      :own.issues.length?'Cette matière n’est plus disponible à ce niveau : la leçon peut seulement être archivée.':''};
}

export function teacherError(error:unknown){
  const code=axios.isAxiosError(error)?error.response?.data?.error:undefined;
  if(code==='not_assigned')return 'Vous n’êtes pas affecté à cette matière et à ce niveau.';
  if(code==='lesson_archived')return 'Cette leçon est archivée : elle ne peut plus être modifiée.';
  return errorMessage(error);
}
