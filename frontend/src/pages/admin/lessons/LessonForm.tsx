import {FormEvent,useState} from 'react';
import {Cycle,levelCode,levelLabel} from '../../../api/children';
import {listAssignments} from '../../../api/assignments';
import {Lesson,updateLesson} from '../../../api/lessons';
import Modal,{secondaryButton} from '../../../components/admin/Modal';
import {LoadFailed,useLoad} from '../../hospital/groups/shared';
import {errorMessage} from './shared';

type Target={subject:{id:number;name:string};school_cycle:Cycle;school_grade:number};
const keyOf=(t:Target)=>`${t.subject.id}:${levelCode(t.school_cycle,t.school_grade)}`;

export default function LessonForm({lesson,onClose,onSaved}:{lesson:Lesson;onClose:()=>void;onSaved:(saved:Lesson)=>void}){
  const [title,setTitle]=useState(lesson.title);
  const [description,setDescription]=useState(lesson.description??'');
  const [order,setOrder]=useState(String(lesson.display_order));
  const [target,setTarget]=useState(keyOf(lesson));
  const [failure,setFailure]=useState('');
  const [busy,setBusy]=useState(false);

  // A lesson can only move to a subject and level assigned to its teacher.
  const assigned=useLoad(signal=>listAssignments({teacherId:lesson.teacher.id,perPage:100},signal),String(lesson.teacher.id));
  const targets:Target[]=[lesson,...(assigned.data?.items??[]).filter(a=>!a.issues.length&&keyOf(a)!==keyOf(lesson))];

  async function submit(event:FormEvent){
    event.preventDefault();
    const position=Number(order);
    if(!title.trim()){setFailure('Le titre est obligatoire.');return}
    if(!/^\d+$/.test(order)||position>2147483647){setFailure('L’ordre d’affichage doit être un nombre entier positif ou nul.');return}
    const chosen=targets.find(t=>keyOf(t)===target)??lesson;
    setFailure('');setBusy(true);
    try{onSaved(await updateLesson(lesson.id,{title:title.trim(),description:description.trim()||null,
      subject_id:chosen.subject.id,school_cycle:chosen.school_cycle,school_grade:chosen.school_grade,display_order:position}))}
    catch(error){setFailure(errorMessage(error));setBusy(false)}
  }

  return(<Modal title="Modifier la leçon" onClose={onClose} busy={busy}>
    <form noValidate onSubmit={submit} className="mt-5 grid gap-4">
      <p>Enseignant : <span className="font-semibold text-navy-dark">{lesson.teacher.full_name}</span></p>
      <label className="font-semibold text-navy-dark">Titre
        <input value={title} maxLength={150} required autoComplete="off" onChange={e=>setTitle(e.target.value)} className="field"/></label>
      <label className="font-semibold text-navy-dark">Description<span className="font-normal text-slate-500"> (facultatif)</span>
        <textarea rows={4} maxLength={2000} value={description} onChange={e=>setDescription(e.target.value)} className="field"/></label>
      <label className="font-semibold text-navy-dark">Matière et niveau
        <select value={target} onChange={e=>setTarget(e.target.value)} className="field bg-white">
          {targets.map(t=><option key={keyOf(t)} value={keyOf(t)}>{t.subject.name} : {levelLabel(t.school_cycle,t.school_grade)}</option>)}
        </select></label>
      {assigned.failure?<LoadFailed text="Impossible de charger les affectations de l’enseignant." retry={assigned.reload}/>
        :!assigned.data&&<p role="status" className="text-sm">Chargement des affectations…</p>}
      <label className="font-semibold text-navy-dark">Ordre d’affichage
        <input type="number" min={0} step={1} inputMode="numeric" value={order} onChange={e=>setOrder(e.target.value)} className="field"/></label>
      {failure&&<p role="alert" className="!text-red-700">{failure}</p>}
      <div className="flex flex-col-reverse gap-3 sm:flex-row sm:justify-end">
        <button type="button" className={secondaryButton} disabled={busy} onClick={onClose}>Annuler</button>
        <button type="submit" className="btn justify-center disabled:opacity-60" disabled={busy}>{busy?'Enregistrement…':'Enregistrer'}</button>
      </div>
    </form>
  </Modal>);
}
