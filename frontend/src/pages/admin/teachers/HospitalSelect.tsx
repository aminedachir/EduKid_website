import {useEffect,useState} from 'react';
import {AssignedHospital,listAssignableHospitals} from '../../../api/teachers';

/** The active hospitals, plus the teacher's current one even if it was deactivated since. */
export default function HospitalSelect({value,current,error,onChange}:{value:string;current:AssignedHospital|null;
  error?:string;onChange:(value:string)=>void}){
  const [hospitals,setHospitals]=useState<AssignedHospital[]>();
  const [failed,setFailed]=useState(false);
  const [version,setVersion]=useState(0);
  useEffect(()=>{
    const controller=new AbortController();
    setFailed(false);setHospitals(undefined);
    listAssignableHospitals(controller.signal)
      .then(list=>{if(!controller.signal.aborted)setHospitals(list)})
      .catch(()=>{if(!controller.signal.aborted)setFailed(true)});
    return()=>controller.abort();
  },[version]);

  const options=hospitals&&current&&!hospitals.some(h=>h.id===current.id)?[current,...hospitals]:hospitals;
  const help=error||(failed?'':options?.length===0?'Aucun hôpital actif. Ajoutez d’abord un hôpital.'
    :current?'':'Un enseignant appartient à un seul hôpital.');

  return(<div>
    <label htmlFor="hospital_id" className="font-semibold text-navy-dark">Établissement</label>
    <select id="hospital_id" name="hospital_id" required disabled={!options} value={options?value:''} onChange={e=>onChange(e.target.value)}
      aria-invalid={!!error} aria-describedby="hospital_id-help" className={`field bg-white ${error?'!border-red-600':''}`}>
      <option value="">{options?'Choisir un hôpital…':failed?'Liste indisponible':'Chargement des hôpitaux…'}</option>
      {options?.map(h=><option key={h.id} value={h.id}>{h.institution_name}{h.is_active?'':' (désactivé)'}</option>)}
    </select>
    <p id="hospital_id-help" className={`mt-1 text-sm ${error?'text-red-700':'text-slate-500'}`}>{help}</p>
    {failed&&<p role="alert" className="text-sm text-red-700">Impossible de charger les hôpitaux.{' '}
      <button type="button" className="font-semibold underline" onClick={()=>setVersion(n=>n+1)}>Réessayer</button></p>}
  </div>);
}
