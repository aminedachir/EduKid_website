import axios from 'axios';
import {CYCLES,levelCode,levelLabel,yearsOf} from '../../api/children';
import type {Issue,OwnAssignment} from '../../api/assignments';
import {errorCode} from '../../pages/admin/hospitals/errors';
import {select} from '../../pages/hospital/groups/shared';

const ISSUES:Record<Issue,string>={teacher_inactive:'Enseignant inactif',hospital_inactive:'Établissement désactivé',
  no_hospital:'Sans établissement',subject_inactive:'Matière inactive',level_unsupported:'Niveau retiré de la matière'};

export function Issues({issues}:{issues:Issue[]}){
  if(!issues.length)return <span className="inline-block rounded-full bg-leaf-soft px-3 py-1 text-sm font-semibold text-leaf-dark">Active</span>;
  return(<span className="flex flex-wrap gap-1">{issues.map(issue=>
    <span key={issue} className="rounded-full bg-[#FFF6DF] px-3 py-1 text-sm font-semibold text-[#855A00]">{ISSUES[issue]}</span>)}</span>);
}

export function LevelFilter({value,onChange}:{value:string;onChange:(value:string)=>void}){
  return(<select aria-label="Niveau scolaire" value={value} onChange={e=>onChange(e.target.value)} className={select}>
    <option value="">Tous les niveaux</option>
    {CYCLES.map(cycle=><optgroup key={cycle.value} label={cycle.label}>
      <option value={cycle.value}>Tout le cycle {cycle.label}</option>
      {yearsOf(cycle.value).map(grade=>{const code=levelCode(cycle.value,grade);return <option key={code} value={code}>{code}</option>})}
    </optgroup>)}
  </select>);
}

/** One teacher's assignments, one block per subject. */
export function BySubject({items}:{items:OwnAssignment[]}){
  const subjects=[...new Map(items.map(item=>[item.subject.id,item.subject])).values()];
  return(<ul className="grid gap-3">{subjects.map(subject=><li key={subject.id} className="min-w-0 rounded-2xl border border-navy/10 bg-white p-4">
    <h3 className="break-words">{subject.name}</h3>
    <ul className="mt-2 grid gap-2">{items.filter(item=>item.subject.id===subject.id).map(item=>
      <li key={item.id} className="flex flex-wrap items-center justify-between gap-2">
        <span className="font-semibold text-navy-dark">{levelLabel(item.school_cycle,item.school_grade)}</span>
        <Issues issues={item.issues}/></li>)}</ul>
  </li>)}</ul>);
}

const MESSAGES:Record<string,string>={
  assignment_exists:'Cet enseignant a déjà cette affectation.',
  invalid_teacher:'Cet enseignant n’existe plus.',
  teacher_inactive:'Le compte de cet enseignant est inactif.',
  hospital_inactive:'Cet enseignant doit être rattaché à un établissement actif.',
  invalid_subject:'Cette matière n’existe pas ou est inactive.',
  level_unsupported:'La matière n’est pas enseignée à ce niveau.'};

export function assignmentError(error:unknown){
  const status=axios.isAxiosError(error)?error.response?.status:undefined;
  if(!status)return 'Serveur injoignable. Vérifiez la connexion, puis réessayez.';
  if(status===404)return 'Cette affectation n’existe plus. Rechargez la page.';
  return MESSAGES[errorCode(error)??'']??'Action impossible pour le moment. Réessayez.';
}
