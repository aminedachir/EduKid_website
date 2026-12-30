import {useEffect,useState} from 'react';
import {Power} from 'lucide-react';
import {Account,AccountDetail,getUser} from '../../../api/users';
import {levelLabel} from '../../../api/children';
import {useAuth} from '../../../auth/AuthContext';
import {ROLES} from '../../../auth/roles';
import Modal,{secondaryButton} from '../../../components/admin/Modal';
import StatusBadge from '../hospitals/StatusBadge';
import {errorMessage} from './errors';
import {formatDate} from '../hospitals/format';

export default function UserDetails({id,onClose,onStatus}:{id:number;
  onClose:()=>void;onStatus:(account:Account)=>void}){
  const [account,setAccount]=useState<AccountDetail>();
  const {user}=useAuth();
  const [failure,setFailure]=useState('');
  const [attempt,setAttempt]=useState(0);
  useEffect(()=>{
    const controller=new AbortController();
    setFailure('');setAccount(undefined);
    getUser(id,controller.signal)
      .then(data=>{if(!controller.signal.aborted)setAccount(data)})
      .catch(error=>{if(!controller.signal.aborted)setFailure(errorMessage(error))});
    return()=>controller.abort();
  },[id,attempt]);

  const profile=account?.profile;
  const info:[string,string][]=!account||!profile?[]:
    account.role==='HOSPITAL'?[['Institution',profile.institution_name??''],['Adresse',profile.address??'Non renseignée'],['Téléphone',profile.phone??'Non renseigné']]:
    account.role==='TEACHER'?[['Spécialité',profile.specialization??'Non renseignée']]:
    [['Année scolaire',levelLabel(profile.school_cycle!,profile.school_grade!)],['Hôpital',profile.hospital!.institution_name],
      ['Date de naissance',profile.date_of_birth?formatDate(profile.date_of_birth):'Non renseignée']];
  const sections:[string,[string,string][]][]=account?[
    ['Compte',[['Rôle',ROLES[account.role].label],
      ...(account.email?[['Adresse e-mail',account.email]] as [string,string][]:[]),
      ...(account.username?[['Nom d’utilisateur',account.username]] as [string,string][]:[]),
      ['Inscrit le',formatDate(account.created_at)]]],
    ...(info.length?[['Profil',info]] as [string,[string,string][]][]:
      [['Profil',[['Informations',account.role==='ADMIN'?'Compte administrateur de la plateforme':'Aucune information de profil']]]] as [string,[string,string][]][])]:[];

  return(<Modal title={account?.full_name??'Fiche du compte'} onClose={onClose}>
    {failure?<div className="mt-5"><p role="alert">{failure}</p><button type="button" className="btn mt-4" onClick={()=>setAttempt(n=>n+1)}>Réessayer</button></div>
    :!account?<p role="status" className="mt-5">Chargement…</p>:<>
      <div className="mt-3"><StatusBadge active={account.is_active}/></div>
      {sections.map(([title,rows])=><section key={title} className="mt-6">
        <h3 className="border-b border-navy/10 pb-2">{title}</h3>
        <dl className="mt-3 grid gap-3 sm:grid-cols-2">{rows.map(([term,value])=><div key={term} className="min-w-0">
          <dt className="text-sm text-slate-500">{term}</dt><dd className="break-words font-semibold text-navy-dark">{value}</dd></div>)}</dl>
      </section>)}
      <div className="mt-7 flex flex-col gap-3 sm:flex-row sm:justify-end">
        {account.id===user?.id?<p className="text-sm">Il s’agit de votre compte : son état ne peut pas être modifié ici.</p>
        :<button type="button" className={secondaryButton} onClick={()=>onStatus(account)}><Power aria-hidden size={18}/>{account.is_active?'Désactiver':'Activer'}</button>}
      </div></>}
  </Modal>);
}
