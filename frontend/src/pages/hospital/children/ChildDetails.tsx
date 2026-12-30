import {useEffect,useState} from 'react';
import {Link,useLocation,useOutletContext,useParams} from 'react-router-dom';
import {ArrowLeft,Pencil,Power,RefreshCw} from 'lucide-react';
import axios from 'axios';
import {getOwnChild,OwnChild,setOwnChildStatus} from '../../../api/hospital';
import {CYCLES,levelLabel} from '../../../api/children';
import {secondaryButton} from '../../../components/admin/Modal';
import {hospitalPath} from '../../../components/hospital/nav';
import type {HospitalContext} from '../../../components/hospital/HospitalLayout';
import StatusBadge from '../../admin/hospitals/StatusBadge';
import {formatDate} from '../../admin/hospitals/format';
import StatusDialog from '../../admin/children/StatusDialog';
import Notice,{statusMessage} from './Notice';
import EditChildDialog from './EditChildDialog';
import {assignChild} from '../../../api/groups';
import ConfirmDialog from '../groups/ConfirmDialog';
import MoveDialog from '../groups/MoveDialog';
import {Unassigned} from '../groups/shared';

const panel='rounded-3xl border border-navy/10 bg-white p-6';

export default function ChildDetails(){
  const {childId=''}=useParams();
  const search=(useLocation().state as {search?:string}|null)?.search;
  const [child,setChild]=useState<OwnChild>();
  const [failure,setFailure]=useState<'missing'|'error'>();
  const [version,setVersion]=useState(0);
  const [confirming,setConfirming]=useState(false);
  const [editing,setEditing]=useState(false);
  const [grouping,setGrouping]=useState<'move'|'remove'>();
  const hospital=useOutletContext<HospitalContext>();
  const [notice,setNotice]=useState('');

  useEffect(()=>{
    const controller=new AbortController();
    setChild(undefined);setFailure(undefined);setNotice('');setEditing(false);setConfirming(false);setGrouping(undefined);
    if(!/^[0-9]+$/.test(childId)){setFailure('missing');return}
    getOwnChild(Number(childId),controller.signal)
      .then(data=>{if(!controller.signal.aborted)setChild(data)})
      .catch(error=>{if(!controller.signal.aborted)setFailure(axios.isAxiosError(error)&&error.response?.status===404?'missing':'error')});
    return()=>controller.abort();
  },[childId,version]);

  return(<div className="mx-auto grid max-w-2xl gap-5">
    <Link to={{pathname:hospitalPath('enfants'),search}} className="flex items-center gap-2 justify-self-start font-semibold text-navy underline"><ArrowLeft aria-hidden size={18}/>Retour à la liste</Link>
    <Notice text={notice} onClose={()=>setNotice('')}/>

    {failure==='missing'?<div className={`${panel} text-center`}><p role="alert">Cet enfant est introuvable.</p></div>
    :failure?<div className={`${panel} text-center`}><p role="alert">Impossible de charger cette fiche.</p>
      <button type="button" className="btn mt-5 gap-2" onClick={()=>setVersion(n=>n+1)}><RefreshCw aria-hidden size={18}/>Réessayer</button></div>
    :!child?<p role="status" className={`${panel} animate-pulse`}>Chargement de la fiche…</p>
    :<section aria-labelledby="child-name" className={panel}>
      <div className="flex flex-wrap items-start justify-between gap-3">
        <h2 id="child-name" className="min-w-0 flex-1 break-words !text-2xl">{child.user.full_name}</h2><StatusBadge active={child.user.is_active}/></div>
      <dl className="mt-5 grid gap-4 sm:grid-cols-2">{[['Nom d’utilisateur',child.user.username],['Cycle scolaire',CYCLES.find(cycle=>cycle.value===child.school_cycle)!.label],
        ['Niveau scolaire',levelLabel(child.school_cycle,child.school_grade)],
        ['Établissement',hospital.name??(hospital.failed?'Indisponible':'Chargement…')],
        ['Date de naissance',child.date_of_birth?formatDate(child.date_of_birth):'Non renseignée'],['Inscrit le',formatDate(child.user.created_at)],
        ['Consentement parental',child.guardian_consent_at?`Confirmé le ${formatDate(child.guardian_consent_at)}`:'Non enregistré']].map(([term,value])=>
        <div key={term} className="min-w-0"><dt className="text-sm text-slate-500">{term}</dt><dd className="font-semibold text-navy-dark [overflow-wrap:anywhere]">{value}</dd></div>)}</dl>
      <div className="mt-5 border-t border-navy/10 pt-4">
        <p className="text-sm text-slate-500">Groupe</p>
        <p className="mt-1 break-words font-semibold text-navy-dark">{child.group
          ?<Link to={`${hospitalPath('groupes')}/${child.group.id}`} className="underline">{child.group.name}</Link>:<Unassigned/>}</p>
        <div className="mt-3 flex flex-col gap-3 sm:flex-row">
          <button type="button" className={secondaryButton} onClick={()=>{setNotice('');setGrouping('move')}}>{child.group?'Changer de groupe':'Affecter à un groupe'}</button>
          {child.group&&<button type="button" className={secondaryButton} onClick={()=>{setNotice('');setGrouping('remove')}}>Retirer du groupe</button>}
        </div>
      </div>
      <div className="mt-6 flex flex-col gap-3 sm:flex-row sm:justify-end">
        <button type="button" className="btn gap-2" onClick={()=>{setNotice('');setEditing(true)}}><Pencil aria-hidden size={18}/>Modifier les informations</button>
        <button type="button" className={`${secondaryButton} gap-2`} onClick={()=>setConfirming(true)}><Power aria-hidden size={18}/>{child.user.is_active?'Désactiver le compte':'Activer le compte'}</button>
      </div>
    </section>}

    {editing&&child&&<EditChildDialog child={child} onClose={()=>setEditing(false)}
      onSaved={saved=>{setEditing(false);setChild(saved);setNotice(`Les informations de « ${saved.user.full_name} » sont enregistrées.`)}}/>}
    {grouping==='move'&&child&&<MoveDialog child={child} onClose={()=>setGrouping(undefined)}
      onDone={saved=>{setGrouping(undefined);setChild(saved);setNotice(`« ${saved.user.full_name} » est maintenant dans « ${saved.group?.name} ».`)}}/>}
    {grouping==='remove'&&child&&<ConfirmDialog title="Retirer du groupe ?" action="Retirer" run={()=>assignChild(child.id,null)} onClose={()=>setGrouping(undefined)}
      onDone={()=>{setGrouping(undefined);setChild({...child,group:null});setNotice(`« ${child.user.full_name} » est maintenant non affecté.`)}}>
      <p>« {child.user.full_name} » sera marqué « Non affecté ». Son compte n’est pas modifié.</p></ConfirmDialog>}
    {confirming&&child&&<StatusDialog child={child} save={setOwnChildStatus} onClose={()=>setConfirming(false)}
      onDone={saved=>{setConfirming(false);setChild(saved);setNotice(statusMessage(saved.user.full_name,saved.user.is_active))}}/>}
  </div>);
}
