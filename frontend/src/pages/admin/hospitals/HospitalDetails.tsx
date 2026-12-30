import {useEffect,useState} from 'react';
import {Pencil,Power} from 'lucide-react';
import {getHospital,Hospital} from '../../../api/hospitals';
import Modal,{secondaryButton} from '../../../components/admin/Modal';
import {formatNumber} from '../../../components/admin/BarList';
import StatusBadge from './StatusBadge';
import {errorMessage} from './errors';
import {formatDate} from './format';

export default function HospitalDetails({id,childCount,onClose,onEdit,onStatus}:{id:number;childCount:number;
  onClose:()=>void;onEdit:(hospital:Hospital)=>void;onStatus:(hospital:Hospital)=>void}){
  const [hospital,setHospital]=useState<Hospital>();
  const [failure,setFailure]=useState('');
  const [attempt,setAttempt]=useState(0);
  useEffect(()=>{
    const controller=new AbortController();
    setFailure('');setHospital(undefined);
    getHospital(id,controller.signal)
      .then(data=>{if(!controller.signal.aborted)setHospital(data)})
      .catch(error=>{if(!controller.signal.aborted)setFailure(errorMessage(error))});
    return()=>controller.abort();
  },[id,attempt]);

  const sections:[string,[string,string][]][]=hospital?[
    ['Établissement',[['Adresse',hospital.address??'Non renseignée'],['Téléphone',hospital.phone??'Non renseigné'],
      ['Enfants inscrits',formatNumber(childCount)]]],
    ['Compte',[['Responsable',hospital.user.full_name],['Adresse e-mail',hospital.user.email],
      ['Créé le',formatDate(hospital.user.created_at)]]]]:[];

  return(<Modal title={hospital?.institution_name??'Fiche de l’hôpital'} onClose={onClose}>
    {failure?<div className="mt-5"><p role="alert">{failure}</p><button type="button" className="btn mt-4" onClick={()=>setAttempt(n=>n+1)}>Réessayer</button></div>
    :!hospital?<p role="status" className="mt-5">Chargement…</p>:<>
      <div className="mt-3"><StatusBadge active={hospital.user.is_active}/></div>
      {sections.map(([title,rows])=><section key={title} className="mt-6">
        <h3 className="border-b border-navy/10 pb-2">{title}</h3>
        <dl className="mt-3 grid gap-3 sm:grid-cols-2">{rows.map(([term,value])=><div key={term} className="min-w-0">
          <dt className="text-sm text-slate-500">{term}</dt><dd className="break-words font-semibold text-navy-dark">{value}</dd></div>)}</dl>
      </section>)}
      <div className="mt-7 flex flex-col gap-3 sm:flex-row sm:justify-end">
        <button type="button" className={secondaryButton} onClick={()=>onStatus(hospital)}><Power aria-hidden size={18}/>{hospital.user.is_active?'Désactiver':'Activer'}</button>
        <button type="button" className="btn justify-center gap-2" onClick={()=>onEdit(hospital)}><Pencil aria-hidden size={18}/>Modifier</button>
      </div></>}
  </Modal>);
}
