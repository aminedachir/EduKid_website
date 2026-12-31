import {FormEvent,useState} from 'react';
import {levelLabel} from '../../../api/children';
import type {TeachingTarget} from '../../../api/teaching';
import {createOwnLesson,FORMATS,Lesson,LessonFormat,updateOwnLesson} from '../../../api/lessons';
import Modal,{secondaryButton} from '../../../components/admin/Modal';
import {targetKey,teacherError} from './shared';

/** Creates a draft, or edits a lesson's metadata without changing its status. */
export default function LessonForm({lesson,targets,onClose,onSaved}:{lesson?:Lesson;targets:TeachingTarget[];
  onClose:()=>void;onSaved:(saved:Lesson)=>void}){
  const [format,setFormat]=useState<LessonFormat|''>(lesson?lesson.content_format??'':'text');
  const [title,setTitle]=useState(lesson?.title??'');
  const [description,setDescription]=useState(lesson?.description??'');
  const [order,setOrder]=useState(lesson?String(lesson.display_order):'');
  const [target,setTarget]=useState(lesson?targetKey(lesson):targets.length===1?targetKey(targets[0]):'');
  const [failure,setFailure]=useState('');
  const [busy,setBusy]=useState(false);

  async function submit(event:FormEvent){
    event.preventDefault();
    const position=order===''?null:Number(order);
    const chosen=targets.find(a=>targetKey(a)===target);
    if(!title.trim()){setFailure('Le titre est obligatoire.');return}
    if(!chosen){setFailure('Choisissez une matière et un niveau.');return}
    if(position!==null&&(!Number.isInteger(position)||position<0||position>2147483647)){
      setFailure('L’ordre d’affichage doit être un nombre entier positif ou nul.');return}
    setFailure('');setBusy(true);
    const data={title:title.trim(),description:description.trim()||null,subject_id:chosen.subject.id,
      school_cycle:chosen.school_cycle,school_grade:chosen.school_grade,content_format:format||undefined};
    try{onSaved(lesson?await updateOwnLesson(lesson.id,{...data,display_order:position??lesson.display_order})
      :await createOwnLesson({...data,display_order:position}))}
    catch(error){setFailure(teacherError(error));setBusy(false)}
  }

  return(<Modal title={lesson?'Modifier la leçon':'Créer une leçon'} onClose={onClose} busy={busy}>
    <form noValidate onSubmit={submit} className="mt-5 grid gap-4">
      <label className="font-semibold text-navy-dark">Titre
        <input value={title} maxLength={150} required autoComplete="off" onChange={e=>setTitle(e.target.value)} className="field"/></label>
      <label className="font-semibold text-navy-dark">Description<span className="font-normal text-slate-500"> (facultatif)</span>
        <textarea rows={4} maxLength={2000} value={description} onChange={e=>setDescription(e.target.value)} className="field"/></label>
      <label className="font-semibold text-navy-dark">Matière et niveau
        <select value={target} required onChange={e=>setTarget(e.target.value)} className="field bg-white">
          <option value="">Choisir une matière et un niveau…</option>
          {targets.map(a=><option key={targetKey(a)} value={targetKey(a)}>{a.subject.name} : {levelLabel(a.school_cycle,a.school_grade)}</option>)}
        </select></label>
      <label className="font-semibold text-navy-dark">Format de la leçon
        <select value={format} onChange={e=>setFormat(e.target.value as LessonFormat|'')} className="field bg-white">
          {lesson&&!lesson.content_format&&<option value="">Non défini</option>}
          {Object.entries(FORMATS).map(([value,label])=><option key={value} value={value}>{label}</option>)}
        </select></label>
      <label className="font-semibold text-navy-dark">Ordre d’affichage<span className="font-normal text-slate-500"> (facultatif)</span>
        <input type="number" min={0} step={1} inputMode="numeric" value={order} onChange={e=>setOrder(e.target.value)} className="field"/></label>
      {failure&&<p role="alert" className="!text-red-700">{failure}</p>}
      <div className="flex flex-col-reverse gap-3 sm:flex-row sm:justify-end">
        <button type="button" className={secondaryButton} disabled={busy} onClick={onClose}>Annuler</button>
        <button type="submit" className="btn justify-center disabled:opacity-60" disabled={busy}>
          {busy?'Enregistrement…':lesson?'Enregistrer':'Enregistrer en brouillon'}</button>
      </div>
    </form>
  </Modal>);
}
