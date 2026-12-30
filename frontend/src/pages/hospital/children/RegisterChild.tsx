import {FormEvent,ReactNode,useState} from 'react';
import {Link,useLocation} from 'react-router-dom';
import {ArrowLeft,CheckCircle2,Eye,EyeOff,Wand2} from 'lucide-react';
import axios from 'axios';
import {OwnChild,registerChild} from '../../../api/hospital';
import {Cycle,CYCLES,levelLabel,yearsOf} from '../../../api/children';
import Modal,{secondaryButton} from '../../../components/admin/Modal';
import {hospitalPath} from '../../../components/hospital/nav';
import {errorCode} from '../../admin/hospitals/errors';
import {useLeaveGuard} from './useLeaveGuard';

const panel='rounded-3xl border border-navy/10 bg-white p-6';
const EMPTY={full_name:'',date_of_birth:'',cycle:'' as Cycle|'',grade:'',username:'',temporary_password:'',consent:false};
type Values=typeof EMPTY;
type Errors=Partial<Record<keyof Values,string>>;

const random=(alphabet:string,length:number)=>
  Array.from(crypto.getRandomValues(new Uint32Array(length)),n=>alphabet[n%alphabet.length]).join('');
// No look-alike characters (0/o, 1/l/i): a child has to type these.
const newPassword=()=>random('abcdefghjkmnpqrstuvwxyz23456789',10);
function newUsername(fullName:string){
  const base=fullName.normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase()
    .split(/[^a-z0-9]+/).filter(Boolean).join('.').slice(0,26).replace(/\.+$/,'');
  return `${base||'eleve'}.${random('23456789',4)}`;
}
export function today(){
  const now=new Date();
  return new Date(now.getTime()-now.getTimezoneOffset()*60000).toISOString().slice(0,10);
}

function check(values:Values):Errors{
  const errors:Errors={};
  const name=values.full_name.trim();
  if(!name)errors.full_name='Ce champ est obligatoire.';
  else if(name.length>150)errors.full_name='150 caractères au maximum.';
  if(values.date_of_birth&&values.date_of_birth>today())errors.date_of_birth='La date ne peut pas être dans le futur.';
  if(!values.cycle)errors.cycle='Choisissez un cycle.';
  if(!values.grade)errors.grade='Choisissez un niveau.';
  if(!/^[a-z0-9._-]{3,32}$/.test(values.username.trim().toLowerCase()))
    errors.username='3 à 32 caractères : lettres sans accent, chiffres, point, tiret ou tiret bas.';
  if(values.temporary_password.length<8)errors.temporary_password='Au moins 8 caractères.';
  if(!values.consent)errors.consent='La confirmation du consentement est obligatoire.';
  return errors;
}

function failureMessage(error:unknown){
  const status=axios.isAxiosError(error)?error.response?.status:undefined;
  if(!status)return 'Serveur injoignable. Avant de réessayer, vérifiez dans la liste que le compte n’a pas déjà été créé.';
  if(status===400)return 'Le serveur a refusé ces informations. Vérifiez les champs.';
  if(status===403)return 'Votre compte ne permet pas d’inscrire des enfants.';
  if(status===409)return 'Ces informations entrent en conflit avec un compte existant.';
  return 'Inscription impossible pour le moment. Réessayez.';
}

export default function RegisterChild(){
  const search=(useLocation().state as {search?:string}|null)?.search;
  const list={pathname:hospitalPath('enfants'),search};
  const [values,setValues]=useState<Values>(EMPTY);
  const [errors,setErrors]=useState<Errors>({});
  const [failure,setFailure]=useState('');
  const [busy,setBusy]=useState(false);
  const [visible,setVisible]=useState(false);
  const [created,setCreated]=useState<{child:OwnChild;password:string}>();
  const dirty=!created&&JSON.stringify(values)!==JSON.stringify(EMPTY);
  const {leave,stay}=useLeaveGuard(dirty);

  function set(patch:Partial<Values>){
    setValues(current=>({...current,...patch}));
    setErrors(current=>({...current,...Object.fromEntries(Object.keys(patch).map(key=>[key,undefined]))}));
  }

  async function submit(event:FormEvent<HTMLFormElement>){
    event.preventDefault();
    const form=event.currentTarget;
    const found=check(values);
    if((form.elements.namedItem('date_of_birth') as HTMLInputElement).validity.badInput)found.date_of_birth='Date incomplète ou invalide.';
    setErrors(found);setFailure('');
    const first=Object.keys(found)[0];
    if(first){(form.elements.namedItem(first) as HTMLElement).focus();return}
    setBusy(true);
    try{
      const child=await registerChild({full_name:values.full_name.trim(),username:values.username.trim().toLowerCase(),
        temporary_password:values.temporary_password,school_cycle:values.cycle as Cycle,school_grade:Number(values.grade),
        date_of_birth:values.date_of_birth||null,guardian_consent:values.consent});
      setCreated({child,password:values.temporary_password});
      window.scrollTo(0,0);
    }catch(error){
      if(errorCode(error)==='username_taken')setErrors({username:'Ce nom d’utilisateur est déjà pris. Choisissez-en un autre.'});
      else setFailure(failureMessage(error));
    }
    setBusy(false);
  }

  const restart=()=>{setValues(EMPTY);setCreated(undefined);setVisible(false)};

  if(created){
    const {child,password}=created;
    return(<section aria-labelledby="created" className={`${panel} mx-auto max-w-2xl`}>
      <CheckCircle2 aria-hidden size={40} className="text-leaf"/>
      <h2 id="created" role="status" className="mt-3 break-words !text-2xl">Le compte de « {child.user.full_name} » est créé.</h2>
      <p className="mt-2">Notez ces identifiants maintenant : le mot de passe ne sera plus affiché.</p>
      <dl className="mt-5 grid gap-4 rounded-2xl bg-navy-soft p-4 sm:grid-cols-2">
        {[['Nom d’utilisateur',child.user.username],['Mot de passe',password],['Niveau',levelLabel(child.school_cycle,child.school_grade)]].map(([term,value])=>
          <div key={term} className="min-w-0"><dt className="text-sm text-slate-500">{term}</dt><dd className="font-semibold text-navy-dark [overflow-wrap:anywhere]">{value}</dd></div>)}</dl>
      <div className="mt-6 flex flex-col-reverse gap-3 sm:flex-row sm:justify-end">
        <button type="button" className={secondaryButton} onClick={restart}>Inscrire un autre enfant</button>
        <Link to={list} className="btn">Retour à la liste</Link>
      </div>
    </section>);
  }

  const help=(name:keyof Values,hint?:string)=>
    <p id={`${name}-help`} className={`mt-1 text-sm ${errors[name]?'text-red-700':'text-slate-500'}`}>{errors[name]||hint}</p>;
  const field=(name:keyof Values)=>({id:name,name,'aria-invalid':!!errors[name],'aria-describedby':`${name}-help`,
    className:`field bg-white ${errors[name]?'!border-red-600':''}`});
  const label=(name:keyof Values,text:ReactNode)=><label htmlFor={name} className="font-semibold text-navy-dark">{text}</label>;
  const suggest='mt-2 inline-flex items-center gap-2 text-sm font-semibold text-navy underline';

  return(<div className="mx-auto grid max-w-2xl gap-5">
    <Link to={list} className="flex items-center gap-2 justify-self-start font-semibold text-navy underline"><ArrowLeft aria-hidden size={18}/>Retour à la liste</Link>
    <form noValidate autoComplete="off" onSubmit={submit} aria-labelledby="register" className={`${panel} grid gap-5 sm:grid-cols-2`}>
      <h2 id="register" className="!text-2xl sm:col-span-2">Inscrire un enfant</h2>
      <div className="sm:col-span-2">{label('full_name','Nom complet de l’enfant')}
        <input {...field('full_name')} maxLength={150} required value={values.full_name} onChange={e=>set({full_name:e.target.value})}/>{help('full_name')}</div>
      <div className="sm:col-span-2">{label('date_of_birth',<>Date de naissance <span className="font-normal text-slate-500">(facultatif)</span></>)}
        <input {...field('date_of_birth')} type="date" max={today()} value={values.date_of_birth} onChange={e=>set({date_of_birth:e.target.value})}/>{help('date_of_birth')}</div>
      <div>{label('cycle','Cycle scolaire')}
        <select {...field('cycle')} required value={values.cycle} onChange={e=>set({cycle:e.target.value as Cycle|'',grade:''})}>
          <option value="">Choisir…</option>{CYCLES.map(c=><option key={c.value} value={c.value}>{c.label}</option>)}</select>{help('cycle')}</div>
      <div>{label('grade','Niveau')}
        <select {...field('grade')} required disabled={!values.cycle} value={values.grade} onChange={e=>set({grade:e.target.value})}>
          <option value="">Choisir…</option>{values.cycle&&yearsOf(values.cycle).map(year=>
            <option key={year} value={year}>{levelLabel(values.cycle as Cycle,year)}</option>)}</select>{help('grade',values.cycle?undefined:'Choisissez d’abord le cycle.')}</div>
      <div className="sm:col-span-2">{label('username','Nom d’utilisateur')}
        <input {...field('username')} maxLength={32} required autoCapitalize="none" spellCheck={false} value={values.username} onChange={e=>set({username:e.target.value})}/>
        {help('username','L’enfant l’utilise pour se connecter.')}
        <button type="button" className={suggest} onClick={()=>set({username:newUsername(values.full_name)})}><Wand2 aria-hidden size={16}/>Proposer un nom d’utilisateur</button></div>
      <div className="sm:col-span-2">{label('temporary_password','Mot de passe')}
        <div className="relative">
          <input {...field('temporary_password')} type={visible?'text':'password'} maxLength={1024} required autoComplete="new-password"
            value={values.temporary_password} onChange={e=>set({temporary_password:e.target.value})}/>
          <button type="button" aria-label={visible?'Masquer le mot de passe':'Afficher le mot de passe'} onClick={()=>setVisible(!visible)}
            className="absolute bottom-0 right-1 top-1 flex items-center px-2 text-navy">{visible?<EyeOff aria-hidden size={18}/>:<Eye aria-hidden size={18}/>}</button>
        </div>{help('temporary_password','Au moins 8 caractères.')}
        <button type="button" className={suggest} onClick={()=>{set({temporary_password:newPassword()});setVisible(true)}}><Wand2 aria-hidden size={16}/>Générer un mot de passe</button></div>
      <div className="rounded-2xl bg-navy-soft p-4 sm:col-span-2">
        <label className="flex items-start gap-3">
          <input id="consent" name="consent" type="checkbox" required checked={values.consent} aria-invalid={!!errors.consent} aria-describedby="consent-help"
            onChange={e=>set({consent:e.target.checked})} className="mt-1 h-5 w-5 shrink-0 accent-leaf"/>
          <span>Je confirme que l’établissement a obtenu le consentement du parent ou tuteur légal avant cette inscription.</span></label>
        {help('consent')}</div>
      {failure&&<p role="alert" className="text-red-700 sm:col-span-2">{failure}</p>}
      <div className="flex flex-col-reverse gap-3 sm:col-span-2 sm:flex-row sm:justify-end">
        <Link to={list} className={secondaryButton}>Annuler</Link>
        <button type="submit" className="btn justify-center disabled:opacity-60" disabled={busy}>{busy?'Inscription…':'Inscrire l’enfant'}</button>
      </div>
    </form>

    {leave&&<Modal title="Quitter sans enregistrer ?" onClose={stay}>
      <p className="mt-4">Les informations saisies seront perdues.</p>
      <div className="mt-6 flex flex-col-reverse gap-3 sm:flex-row sm:justify-end">
        <button type="button" className={secondaryButton} onClick={stay}>Continuer la saisie</button>
        <button type="button" className="inline-flex min-h-[2.75rem] items-center justify-center rounded-full bg-red-700 px-6 font-semibold text-white hover:bg-red-800" onClick={leave}>Quitter</button>
      </div>
    </Modal>}
  </div>);
}
