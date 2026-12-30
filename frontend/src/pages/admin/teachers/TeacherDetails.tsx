import {useEffect,useState} from 'react';
import {Pencil,Power} from 'lucide-react';
import {getTeacher,Teacher} from '../../../api/teachers';
import Modal,{secondaryButton} from '../../../components/admin/Modal';
import StatusBadge from '../hospitals/StatusBadge';
import {errorMessage} from './errors';
import TeacherSubjects from '../assignments/TeacherSubjects';
import {formatDate} from '../hospitals/format';

export default function TeacherDetails({id,onClose,onEdit,onStatus}:{id:number;
  onClose:()=>void;onEdit:(teacher:Teacher)=>void;onStatus:(teacher:Teacher)=>void}){
  const [teacher,setTeacher]=useState<Teacher>();
  const [failure,setFailure]=useState('');
  const [attempt,setAttempt]=useState(0);
  useEffect(()=>{
    const controller=new AbortController();
    setFailure('');setTeacher(undefined);
    getTeacher(id,controller.signal)
      .then(data=>{if(!controller.signal.aborted)setTeacher(data)})
      .catch(error=>{if(!controller.signal.aborted)setFailure(errorMessage(error))});
    return()=>controller.abort();
  },[id,attempt]);

  const sections:[string,[string,string][]][]=teacher?[
    ['Enseignant',[['Établissement',teacher.hospital?teacher.hospital.institution_name+(teacher.hospital.is_active?'':' (désactivé)'):'Non affecté'],
      ['Spécialité',teacher.specialization??'Non renseignée']]],
    ['Compte',[['Adresse e-mail',teacher.user.email],['Créé le',formatDate(teacher.user.created_at)]]]]:[];

  return(<Modal title={teacher?.user.full_name??'Fiche de l’enseignant'} onClose={onClose}>
    {failure?<div className="mt-5"><p role="alert">{failure}</p><button type="button" className="btn mt-4" onClick={()=>setAttempt(n=>n+1)}>Réessayer</button></div>
    :!teacher?<p role="status" className="mt-5">Chargement…</p>:<>
      <div className="mt-3"><StatusBadge active={teacher.user.is_active}/></div>
      {!teacher.hospital&&<p className="mt-4 rounded-2xl bg-[#FFF6DF] p-4 !text-[#855A00]">Aucun hôpital n’est affecté à cet enseignant. Utilisez « Modifier » pour en choisir un.</p>}
      {sections.map(([title,rows])=><section key={title} className="mt-6">
        <h3 className="border-b border-navy/10 pb-2">{title}</h3>
        <dl className="mt-3 grid gap-3 sm:grid-cols-2">{rows.map(([term,value])=><div key={term} className="min-w-0">
          <dt className="text-sm text-slate-500">{term}</dt><dd className="break-words font-semibold text-navy-dark">{value}</dd></div>)}</dl>
      </section>)}
      <TeacherSubjects teacherId={teacher.id}/>
      <div className="mt-7 flex flex-col gap-3 sm:flex-row sm:justify-end">
        <button type="button" className={secondaryButton} onClick={()=>onStatus(teacher)}><Power aria-hidden size={18}/>{teacher.user.is_active?'Désactiver':'Activer'}</button>
        <button type="button" className="btn justify-center gap-2" onClick={()=>onEdit(teacher)}><Pencil aria-hidden size={18}/>Modifier</button>
      </div></>}
  </Modal>);
}
