import {useState} from 'react';
import {useOutletContext} from 'react-router-dom';
import {Appearance,getAppearance,getHealth,getPlatform,getProfile,Health,Platform,updateAppearance,updatePlatform,updateProfile} from '../../../api/settings';
import {useAuth} from '../../../auth/AuthContext';
import {ROLES} from '../../../auth/roles';
import StatusBadge from '../hospitals/StatusBadge';
import {errorMessage} from '../hospitals/errors';
import EditForm,{Field} from './EditForm';
import Section from './Section';

const PROFILE:Field[]=[{name:'full_name',label:'Nom complet',max:150,required:true}];
const PLATFORM:Field[]=[
  {name:'platform_name',label:'Nom de la plateforme',max:100,required:true},
  {name:'description',label:'Description',max:500,multiline:true},
  {name:'contact_email',label:'E-mail de contact officiel',max:254,type:'email',
    check:v=>/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(v)?undefined:'Saisissez une adresse e-mail valide.'},
  {name:'contact_phone',label:'Téléphone officiel',max:30,type:'tel',
    check:v=>/^[0-9+() .-]+$/.test(v)&&v.replace(/\D/g,'').length>=6?undefined:'Saisissez un numéro de téléphone valide.'}];

const toForm=(p:Platform)=>({platform_name:p.platform_name,description:p.description??'',
  contact_email:p.contact_email??'',contact_phone:p.contact_phone??''});

// A server that answers 503 still tells us that the database is the problem.
async function loadHealth(signal:AbortSignal):Promise<Health>{
  try{return await getHealth(signal)}
  catch(error){
    const body=(error as {response?:{data?:Health}}).response?.data;
    if(body?.database)return body;
    throw error;
  }
}

function Motion({value,onSaved}:{value:Appearance;onSaved:(value:Appearance)=>void}){
  const [busy,setBusy]=useState(false);
  const [message,setMessage]=useState<{ok:boolean;text:string}>();
  async function change(reduce_motion:boolean){
    setBusy(true);setMessage(undefined);
    try{onSaved(await updateAppearance({reduce_motion}));setMessage({ok:true,text:'Préférence enregistrée.'})}
    catch(error){setMessage({ok:false,text:errorMessage(error)})}
    finally{setBusy(false)}
  }
  return(<>
    <label className="flex cursor-pointer items-start gap-3">
      <input type="checkbox" className="mt-1 h-5 w-5 shrink-0 accent-leaf" checked={value.reduce_motion} disabled={busy}
        onChange={e=>void change(e.target.checked)}/>
      <span><span className="font-semibold text-navy-dark">Réduire les animations</span>
        <span className="block text-sm">Désactive les animations et les transitions de votre espace d’administration.</span></span>
    </label>
    {message&&<p role={message.ok?'status':'alert'} className={`mt-3 ${message.ok?'font-semibold text-leaf-dark':'text-red-700'}`}>{message.text}</p>}
  </>);
}

const row='flex flex-wrap items-center justify-between gap-2';

export default function Settings(){
  const {refreshUser}=useAuth();
  const {setReduceMotion}=useOutletContext<{setReduceMotion:(value:boolean)=>void}>();
  return(<div className="grid items-start gap-5 xl:grid-cols-2">
    <Section title="Mon compte" load={getProfile}>{(profile,setProfile)=><>
      <dl className="mb-4 grid gap-2">
        <div className={row}><dt className="text-slate-500">Adresse e-mail</dt><dd className="min-w-0 break-all font-semibold text-navy-dark">{profile.email}</dd></div>
        <div className={row}><dt className="text-slate-500">Rôle</dt><dd className="font-semibold text-navy-dark">{ROLES[profile.role].label}</dd></div>
        <div className={row}><dt className="text-slate-500">État</dt><dd><StatusBadge active={profile.is_active}/></dd></div>
      </dl>
      <EditForm fields={PROFILE} saved={{full_name:profile.full_name}} onSave={async v=>{
        setProfile(await updateProfile(v.full_name));
        await refreshUser().catch(()=>{}); // saved already; the header catches up on the next visit
      }}/></>}</Section>

    <Section title="Informations de la plateforme" load={getPlatform}>{(platform,setPlatform)=>
      <EditForm fields={PLATFORM} saved={toForm(platform)} onSave={async v=>setPlatform(await updatePlatform({
        platform_name:v.platform_name,description:v.description||null,
        contact_email:v.contact_email||null,contact_phone:v.contact_phone||null}))}/>}</Section>

    <Section title="Apparence" load={getAppearance}>{(appearance,setAppearance)=>
      <Motion value={appearance} onSaved={value=>{setAppearance(value);setReduceMotion(value.reduce_motion)}}/>}</Section>

    <Section title="Informations système" load={loadHealth}>{health=><dl className="grid gap-2">
      <div className={row}><dt className="text-slate-500">Serveur</dt><dd className="font-semibold text-navy-dark">{health.status==='ok'?'Opérationnel':'En erreur'}</dd></div>
      <div className={row}><dt className="text-slate-500">Base de données</dt><dd className="font-semibold text-navy-dark">{health.database==='connected'?'Connectée':'Indisponible'}</dd></div>
    </dl>}</Section>
  </div>);
}
