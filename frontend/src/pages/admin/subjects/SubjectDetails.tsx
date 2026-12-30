import {useEffect,useState} from 'react';
import {Pencil,Power} from 'lucide-react';
import {getSubject,Subject} from '../../../api/subjects';
import Modal,{secondaryButton} from '../../../components/admin/Modal';
import {formatDate} from '../hospitals/format';
import {errorMessage} from './errors';
import {Levels,StatusBadge} from './shared';

export default function SubjectDetails({id,onClose,onEdit,onStatus}:{id:number;onClose:()=>void;
  onEdit:(subject:Subject)=>void;onStatus:(subject:Subject)=>void}){
  const [subject,setSubject]=useState<Subject>();
  const [failure,setFailure]=useState('');
  const [attempt,setAttempt]=useState(0);
  useEffect(()=>{
    const controller=new AbortController();
    setFailure('');setSubject(undefined);
    getSubject(id,controller.signal)
      .then(data=>{if(!controller.signal.aborted)setSubject(data)})
      .catch(error=>{if(!controller.signal.aborted)setFailure(errorMessage(error))});
    return()=>controller.abort();
  },[id,attempt]);

  return(<Modal title={subject?.name??'Fiche de la matière'} onClose={onClose}>
    {failure?<div className="mt-5"><p role="alert">{failure}</p><button type="button" className="btn mt-4" onClick={()=>setAttempt(n=>n+1)}>Réessayer</button></div>
    :!subject?<p role="status" className="mt-5">Chargement…</p>:<>
      <div className="mt-3"><StatusBadge active={subject.is_active}/></div>
      <dl className="mt-6 grid gap-4 sm:grid-cols-2">
        <div className="min-w-0 sm:col-span-2"><dt className="text-sm text-slate-500">Description</dt>
          <dd className="whitespace-pre-line break-words font-semibold text-navy-dark">{subject.description??'Non renseignée'}</dd></div>
        <div className="sm:col-span-2"><dt className="text-sm text-slate-500">Niveaux scolaires</dt><dd className="mt-1"><Levels levels={subject.levels}/></dd></div>
        <div><dt className="text-sm text-slate-500">Créée le</dt><dd className="font-semibold text-navy-dark">{formatDate(subject.created_at)}</dd></div>
        <div><dt className="text-sm text-slate-500">Modifiée le</dt><dd className="font-semibold text-navy-dark">{formatDate(subject.updated_at)}</dd></div>
      </dl>
      <div className="mt-7 flex flex-col gap-3 sm:flex-row sm:justify-end">
        <button type="button" className={secondaryButton} onClick={()=>onStatus(subject)}><Power aria-hidden size={18}/>{subject.is_active?'Désactiver':'Activer'}</button>
        <button type="button" className="btn justify-center gap-2" onClick={()=>onEdit(subject)}><Pencil aria-hidden size={18}/>Modifier</button>
      </div></>}
  </Modal>);
}
