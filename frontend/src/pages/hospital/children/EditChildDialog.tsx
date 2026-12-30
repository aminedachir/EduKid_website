import {FormEvent,ReactNode,useState} from 'react';
import axios from 'axios';
import {OwnChild,updateOwnChild} from '../../../api/hospital';
import {Cycle,CYCLES,levelLabel,yearsOf} from '../../../api/children';
import Modal,{secondaryButton} from '../../../components/admin/Modal';
import {today} from './RegisterChild';
import {errorCode} from '../../admin/hospitals/errors';

type Name='full_name'|'cycle'|'grade'|'date_of_birth';

function failureMessage(error:unknown){
  const status=axios.isAxiosError(error)?error.response?.status:undefined;
  if(!status)return 'Serveur injoignable. Vérifiez la connexion, puis réessayez.';
  if(status===404)return 'Ce compte enfant n’existe plus.';
  if(status===400)return 'Le serveur a refusé ces informations. Vérifiez les champs.';
  if(errorCode(error)==='child_in_group')return 'Retirez d’abord l’enfant de son groupe pour changer son niveau scolaire.';
  if(status===409)return 'Ces informations entrent en conflit avec un compte existant.';
  return 'Enregistrement impossible pour le moment. Réessayez.';
}

export default function EditChildDialog({child,onClose,onSaved}:{child:OwnChild;onClose:()=>void;onSaved:(saved:OwnChild)=>void}){
  const [values,setValues]=useState({full_name:child.user.full_name,cycle:child.school_cycle as Cycle,
    grade:String(child.school_grade),date_of_birth:child.date_of_birth??''});
  const [errors,setErrors]=useState<Partial<Record<Name,string>>>({});
  const [failure,setFailure]=useState('');
  const [busy,setBusy]=useState(false);

  function set(patch:Partial<typeof values>){
    setValues(current=>({...current,...patch}));
    setErrors(current=>({...current,...Object.fromEntries(Object.keys(patch).map(key=>[key,undefined]))}));
  }

  async function submit(event:FormEvent<HTMLFormElement>){
    event.preventDefault();
    const form=event.currentTarget;
    const name=values.full_name.trim();
    const found:Partial<Record<Name,string>>={};
    if(!name)found.full_name='Ce champ est obligatoire.';
    else if(name.length>150)found.full_name='150 caractères au maximum.';
    if(!values.grade)found.grade='Choisissez un niveau.';
    // A half-typed date reads as empty, which would erase the stored one.
    if((form.elements.namedItem('date_of_birth') as HTMLInputElement).validity.badInput)found.date_of_birth='Date incomplète ou invalide.';
    else if(values.date_of_birth>today())found.date_of_birth='La date ne peut pas être dans le futur.';
    setErrors(found);setFailure('');
    const first=Object.keys(found)[0];
    if(first){(form.elements.namedItem(first) as HTMLElement).focus();return}
    setBusy(true);
    try{
      onSaved(await updateOwnChild(child.id,{full_name:name,username:child.user.username,school_cycle:values.cycle,
        school_grade:Number(values.grade),date_of_birth:values.date_of_birth||null}));
    }catch(error){setFailure(failureMessage(error));setBusy(false)}
  }

  const field=(name:Name)=>({id:`edit-${name}`,name,'aria-invalid':!!errors[name],'aria-describedby':`edit-${name}-help`,
    className:`field bg-white ${errors[name]?'!border-red-600':''}`});
  const label=(name:Name,text:ReactNode)=><label htmlFor={`edit-${name}`} className="font-semibold text-navy-dark">{text}</label>;
  const help=(name:Name)=><p id={`edit-${name}-help`} className="mt-1 text-sm text-red-700">{errors[name]}</p>;

  return(<Modal title="Modifier les informations" onClose={onClose} busy={busy}>
    <form noValidate onSubmit={submit} className="mt-5 grid gap-4 sm:grid-cols-2">
      <div className="sm:col-span-2">{label('full_name','Nom complet de l’enfant')}
        <input {...field('full_name')} maxLength={150} required autoComplete="off" value={values.full_name} onChange={e=>set({full_name:e.target.value})}/>{help('full_name')}</div>
      <div>{label('cycle','Cycle scolaire')}
        <select {...field('cycle')} disabled={!!child.group} value={values.cycle} onChange={e=>set({cycle:e.target.value as Cycle,grade:''})}>
          {CYCLES.map(cycle=><option key={cycle.value} value={cycle.value}>{cycle.label}</option>)}</select>{help('cycle')}</div>
      <div>{label('grade','Niveau')}
        <select {...field('grade')} required disabled={!!child.group} value={values.grade} onChange={e=>set({grade:e.target.value})}>
          <option value="">Choisir…</option>{yearsOf(values.cycle).map(year=><option key={year} value={year}>{levelLabel(values.cycle,year)}</option>)}</select>{help('grade')}</div>
      {child.group&&<p className="text-sm text-slate-500 sm:col-span-2">Pour changer le niveau, retirez d’abord l’enfant du groupe « {child.group.name} ».</p>}
      <div className="sm:col-span-2">{label('date_of_birth',<>Date de naissance <span className="font-normal text-slate-500">(facultatif)</span></>)}
        <input {...field('date_of_birth')} type="date" max={today()} value={values.date_of_birth} onChange={e=>set({date_of_birth:e.target.value})}/>{help('date_of_birth')}</div>
      {failure&&<p role="alert" className="text-red-700 sm:col-span-2">{failure}</p>}
      <div className="flex flex-col-reverse gap-3 sm:col-span-2 sm:flex-row sm:justify-end">
        <button type="button" className={secondaryButton} disabled={busy} onClick={onClose}>Annuler</button>
        <button type="submit" className="btn justify-center disabled:opacity-60" disabled={busy}>{busy?'Enregistrement…':'Enregistrer'}</button>
      </div>
    </form>
  </Modal>);
}
