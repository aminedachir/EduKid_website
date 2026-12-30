import {useEffect,useState} from 'react';
import {Power} from 'lucide-react';
import {Child,getChild,levelLabel} from '../../../api/children';
import Modal,{secondaryButton} from '../../../components/admin/Modal';
import StatusBadge from '../hospitals/StatusBadge';
import {errorMessage} from './errors';
import {formatDate} from '../hospitals/format';

export default function ChildDetails({id,onClose,onStatus}:{id:number;
  onClose:()=>void;onStatus:(child:Child)=>void}){
  const [child,setChild]=useState<Child>();
  const [failure,setFailure]=useState('');
  const [attempt,setAttempt]=useState(0);
  useEffect(()=>{
    const controller=new AbortController();
    setFailure('');setChild(undefined);
    getChild(id,controller.signal)
      .then(data=>{if(!controller.signal.aborted)setChild(data)})
      .catch(error=>{if(!controller.signal.aborted)setFailure(errorMessage(error))});
    return()=>controller.abort();
  },[id,attempt]);

  const sections:[string,[string,string][]][]=child?[
    ['Scolarité',[['Année scolaire',levelLabel(child.school_cycle,child.school_grade)],['Hôpital',child.hospital.institution_name],
      ['Date de naissance',child.date_of_birth?formatDate(child.date_of_birth):'Non renseignée']]],
    ['Compte',[['Nom d’utilisateur',child.user.username],['Inscrit le',formatDate(child.user.created_at)]]]]:[];

  return(<Modal title={child?.user.full_name??'Fiche de l’enfant'} onClose={onClose}>
    {failure?<div className="mt-5"><p role="alert">{failure}</p><button type="button" className="btn mt-4" onClick={()=>setAttempt(n=>n+1)}>Réessayer</button></div>
    :!child?<p role="status" className="mt-5">Chargement…</p>:<>
      <div className="mt-3"><StatusBadge active={child.user.is_active}/></div>
      {sections.map(([title,rows])=><section key={title} className="mt-6">
        <h3 className="border-b border-navy/10 pb-2">{title}</h3>
        <dl className="mt-3 grid gap-3 sm:grid-cols-2">{rows.map(([term,value])=><div key={term} className="min-w-0">
          <dt className="text-sm text-slate-500">{term}</dt><dd className="break-words font-semibold text-navy-dark">{value}</dd></div>)}</dl>
      </section>)}
      <div className="mt-7 flex flex-col gap-3 sm:flex-row sm:justify-end">
        <button type="button" className={secondaryButton} onClick={()=>onStatus(child)}><Power aria-hidden size={18}/>{child.user.is_active?'Désactiver':'Activer'}</button>
      </div></>}
  </Modal>);
}
