import {FormEvent,useEffect,useState} from 'react';
import {levelCode,levelLabel} from '../../../api/children';
import {Assignment,createAssignments,listAssignments,updateAssignment} from '../../../api/assignments';
import {listSubjects,Subject} from '../../../api/subjects';
import {listTeachers,Teacher} from '../../../api/teachers';
import Modal,{secondaryButton} from '../../../components/admin/Modal';
import {assignmentError} from '../../../components/assignments/shared';
import {LoadFailed,useLoad} from '../../hospital/groups/shared';

// The lists are paginated by the server: read every page.
async function every<T>(load:(page:number)=>Promise<{items:T[];total:number}>){
  const found:T[]=[];
  for(let page=1;;page++){
    const data=await load(page);
    found.push(...data.items);
    if(!data.items.length||found.length>=data.total)return found;
  }
}
async function loadChoices(signal:AbortSignal){
  const [teachers,subjects]=await Promise.all([
    every<Teacher>(page=>listTeachers('','active',page,signal)),
    every<Subject>(page=>listSubjects('','active',page,signal))]);
  return {teachers:teachers.filter(t=>t.hospital?.is_active)
    .sort((a,b)=>a.user.full_name.localeCompare(b.user.full_name,'fr')),subjects};
}

/** Creates assignments, or edits the subject and level of one. */
export default function AssignmentForm({assignment,teacherId,onClose,onSaved}:{assignment?:Assignment;teacherId?:number;
  onClose:()=>void;onSaved:(message:string)=>void}){
  const choices=useLoad(loadChoices,'choices');
  const [teacher,setTeacher]=useState(String(assignment?.teacher.id??teacherId??''));
  const [subject,setSubject]=useState(String(assignment?.subject.id??''));
  const [codes,setCodes]=useState<string[]>(assignment?[levelCode(assignment.school_cycle,assignment.school_grade)]:[]);
  const [taken,setTaken]=useState<string[]>([]);
  const [failure,setFailure]=useState('');
  const [busy,setBusy]=useState(false);

  // The levels this teacher already has for the subject cannot be chosen again.
  useEffect(()=>{
    setTaken([]);
    if(!teacher||!subject)return;
    const controller=new AbortController();
    listAssignments({teacherId:Number(teacher),subjectId:subject,perPage:100},controller.signal)
      .then(data=>{if(!controller.signal.aborted)setTaken(data.items.filter(item=>item.id!==assignment?.id)
        .map(item=>levelCode(item.school_cycle,item.school_grade)))})
      .catch(()=>{}); // the server still refuses duplicates
    return()=>controller.abort();
  },[teacher,subject]);

  const chosen=choices.data?.subjects.find(s=>String(s.id)===subject);
  const levels=chosen?.levels??[];
  const wanted=levels.filter(l=>{const code=levelCode(l.school_cycle,l.school_grade);return codes.includes(code)&&!taken.includes(code)});
  // A teacher already chosen (from the filter) may not be assignable.
  const eligible=!!assignment||!!choices.data?.teachers.some(t=>String(t.id)===teacher);

  async function submit(event:FormEvent){
    event.preventDefault();
    if(!eligible||!chosen||!wanted.length){setFailure('Choisissez un enseignant, une matière et au moins un niveau.');return}
    setFailure('');setBusy(true);
    try{
      if(assignment)await updateAssignment(assignment.id,chosen.id,wanted[0]);
      else await createAssignments(Number(teacher),chosen.id,wanted);
      onSaved(assignment?'L’affectation a été modifiée.':wanted.length>1?`${wanted.length} affectations ont été ajoutées.`:'L’affectation a été ajoutée.');
    }catch(error){setFailure(assignmentError(error));setBusy(false)}
  }

  return(<Modal title={assignment?'Modifier l’affectation':'Affecter une matière'} onClose={onClose} busy={busy}>
    {choices.failure?<div className="mt-5"><LoadFailed text="Impossible de charger les enseignants et les matières." retry={choices.reload}/></div>
    :!choices.data?<p role="status" className="mt-5">Chargement…</p>
    :<form noValidate onSubmit={submit} className="mt-5 grid gap-4">
      {assignment?<p className="font-semibold !text-navy-dark">Enseignant : {assignment.teacher.full_name}</p>
      :<label className="font-semibold text-navy-dark">Enseignant
        <select value={eligible?teacher:''} onChange={e=>{setTeacher(e.target.value);setCodes([]);setFailure('')}} className="field">
          <option value="">Choisir un enseignant actif</option>
          {choices.data.teachers.map(t=><option key={t.id} value={t.id}>{t.user.full_name} — {t.hospital!.institution_name}</option>)}
        </select></label>}
      <label className="font-semibold text-navy-dark">Matière
        <select value={chosen?subject:''} onChange={e=>{setSubject(e.target.value);setCodes([]);setFailure('')}} className="field">
          <option value="">Choisir une matière active</option>
          {choices.data.subjects.map(s=><option key={s.id} value={s.id}>{s.name}</option>)}
        </select></label>
      <fieldset>
        <legend className="font-semibold text-navy-dark">{assignment?'Niveau':'Niveaux'}</legend>
        {!chosen?<p className="mt-1 text-sm">Choisissez d’abord une matière.</p>
        :!levels.length?<p className="mt-1 text-sm">Cette matière n’a aucun niveau. Ajoutez-en dans « Matières ».</p>
        :<div className="mt-2 flex flex-wrap gap-2">{levels.map(l=>{
          const code=levelCode(l.school_cycle,l.school_grade),used=taken.includes(code);
          return(<label key={code} title={levelLabel(l.school_cycle,l.school_grade)}
            className={`flex min-h-[2.75rem] items-center gap-2 rounded-full border border-navy/20 px-4 has-[:checked]:border-leaf has-[:checked]:bg-leaf-soft ${used?'opacity-50':'cursor-pointer'}`}>
            <input type={assignment?'radio':'checkbox'} name="level" disabled={used} checked={!used&&codes.includes(code)} className="h-4 w-4 accent-[#0E8A5F]"
              onChange={e=>setCodes(current=>assignment?[code]:e.target.checked?[...current,code]:current.filter(c=>c!==code))}/>
            <span className="font-semibold text-navy-dark">{code}</span>{used&&<span className="text-sm">déjà affecté</span>}</label>);
        })}</div>}
      </fieldset>
      {failure&&<p role="alert" className="!text-red-700">{failure}</p>}
      <div className="flex flex-col-reverse gap-3 sm:flex-row sm:justify-end">
        <button type="button" className={secondaryButton} disabled={busy} onClick={onClose}>Annuler</button>
        <button type="submit" className="btn justify-center disabled:opacity-60" disabled={busy}>{busy?'Enregistrement…':assignment?'Enregistrer':'Affecter'}</button>
      </div>
    </form>}
  </Modal>);
}
