import {Pencil} from 'lucide-react';
import {levelLabel} from '../../../api/children';
import type {TeachingTarget} from '../../../api/teaching';
import {FORMATS,getOwnLesson,Lesson} from '../../../api/lessons';
import Modal,{secondaryButton} from '../../../components/admin/Modal';
import {LoadFailed,useLoad} from '../../hospital/groups/shared';
import {formatDay,StatusBadge} from '../../admin/lessons/shared';
import {rights,TEACHER_ACTIONS,TeacherAction} from './shared';

export default function LessonDetails({id,targets,onClose,onEdit,onAction}:{id:number;targets?:TeachingTarget[];
  onClose:()=>void;onEdit:(lesson:Lesson)=>void;onAction:(lesson:Lesson,action:TeacherAction)=>void}){
  const {data:lesson,failure,reload}=useLoad(signal=>getOwnLesson(id,signal),String(id));
  const allowed=lesson&&targets?rights(lesson,targets):undefined;
  const rows=lesson?[['Matière',lesson.subject.name],['Niveau scolaire',levelLabel(lesson.school_cycle,lesson.school_grade)],
    ['Format',lesson.content_format?FORMATS[lesson.content_format]:'Non défini'],['Ordre d’affichage',String(lesson.display_order)],['Créée le',formatDay(lesson.created_at)],
    ['Dernière mise à jour',formatDay(lesson.updated_at)]]:[];

  return(<Modal title={lesson?.title??'Fiche de la leçon'} onClose={onClose}>
    {failure?<div className="mt-5"><LoadFailed text="Impossible de charger la leçon." retry={reload}/></div>
    :!lesson?<p role="status" className="mt-5">Chargement…</p>:<>
      <div className="mt-3"><StatusBadge status={lesson.status}/></div>
      {allowed?.blocked&&<p className="mt-4 text-sm">{allowed.blocked}</p>}
      <dl className="mt-6 grid gap-4 sm:grid-cols-2">
        <div className="min-w-0 sm:col-span-2"><dt className="text-sm text-slate-500">Description</dt>
          <dd className="whitespace-pre-line break-words font-semibold text-navy-dark">{lesson.description??'Non renseignée'}</dd></div>
        {rows.map(([term,value])=><div key={term} className="min-w-0"><dt className="text-sm text-slate-500">{term}</dt>
          <dd className="break-words font-semibold text-navy-dark">{value}</dd></div>)}
      </dl>
      <div className="mt-7 flex flex-col gap-3 sm:flex-row sm:flex-wrap sm:justify-end">
        {allowed?.actions.map(action=>{const {label,icon:Icon}=TEACHER_ACTIONS[action];
          return <button key={action} type="button" className={secondaryButton} onClick={()=>onAction(lesson,action)}><Icon aria-hidden size={18}/>{label}</button>})}
        {allowed?.edit&&<button type="button" className="btn justify-center gap-2" onClick={()=>onEdit(lesson)}><Pencil aria-hidden size={18}/>Modifier</button>}
      </div></>}
  </Modal>);
}
