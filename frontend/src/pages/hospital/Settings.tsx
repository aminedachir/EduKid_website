import {useOutletContext} from 'react-router-dom';
import {getHospitalSettings,HospitalSettings,updateHospitalSettings} from '../../api/hospital';
import {useAuth} from '../../auth/AuthContext';
import {ROLES} from '../../auth/roles';
import type {HospitalContext} from '../../components/hospital/HospitalLayout';
import StatusBadge from '../admin/hospitals/StatusBadge';
import {formatDate} from '../admin/hospitals/format';
import EditForm,{Field} from '../admin/settings/EditForm';
import Section from '../admin/settings/Section';

// Same rule as the server. A number already stored may be kept as it is.
const fields=(storedPhone:string):Field[]=>[
  {name:'institution_name',label:'Nom de l’établissement',max:200,required:true},
  {name:'full_name',label:'Nom du responsable',max:150,required:true},
  {name:'address',label:'Adresse (commune, wilaya)',max:300},
  {name:'phone',label:'Téléphone',max:30,type:'tel',
    check:v=>v===storedPhone||(/^[0-9+() .-]+$/.test(v)&&v.replace(/\D/g,'').length>=6)?undefined:'Saisissez un numéro de téléphone valide.'}];

const toForm=(s:HospitalSettings)=>({institution_name:s.institution_name,full_name:s.full_name,
  address:s.address??'',phone:s.phone??''});

const row='flex flex-wrap items-center justify-between gap-2';
const value='min-w-0 font-semibold text-navy-dark [overflow-wrap:anywhere]';

export default function Settings(){
  const {refreshUser}=useAuth();
  const {retry:refreshHospital}=useOutletContext<HospitalContext>();
  return(<div className="mx-auto max-w-2xl">
    <Section title="Mon établissement" load={getHospitalSettings}>{(settings,setSettings)=><>
      <dl aria-label="Informations du compte" className="grid gap-2">
        <div className={row}><dt className="text-slate-500">Adresse e-mail du compte</dt><dd className={value}>{settings.email}</dd></div>
        <div className={row}><dt className="text-slate-500">Rôle</dt><dd className={value}>{ROLES[settings.role].label}</dd></div>
        <div className={row}><dt className="text-slate-500">État du compte</dt><dd><StatusBadge active={settings.is_active}/></dd></div>
        <div className={row}><dt className="text-slate-500">Compte créé le</dt><dd className={value}>{formatDate(settings.created_at)}</dd></div>
        <div className={row}><dt className="text-slate-500">Identifiant de l’établissement</dt><dd className={value}>{settings.id}</dd></div>
      </dl>
      <p className="mt-3 text-sm text-slate-500">Ces informations ne sont pas modifiables ici. Pour les corriger, contactez l’administrateur.</p>
      <h3 className="mb-4 mt-6 border-t border-navy/10 pt-5 !text-lg">Informations modifiables</h3>
      <EditForm fields={fields(settings.phone??'')} saved={toForm(settings)} onSave={async v=>{
        setSettings(await updateHospitalSettings({institution_name:v.institution_name,full_name:v.full_name,
          address:v.address||null,phone:v.phone||null}));
        refreshHospital(); // the header shows the establishment name
        await refreshUser().catch(()=>{}); // saved already; the name catches up on the next visit
      }}/></>}</Section>
  </div>);
}
