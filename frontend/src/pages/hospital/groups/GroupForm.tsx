import {FormEvent,useState} from 'react';
import {createGroup,Group,listOwnTeachers,updateGroup} from '../../../api/groups';
import {Cycle,CYCLES,levelLabel,yearsOf} from '../../../api/children';
import Modal,{secondaryButton} from '../../../components/admin/Modal';
import {errorCode} from '../../admin/hospitals/errors';
import {groupError,useLoad} from './shared';

type Name='name'|'teacher'|'cycle'|'grade';

export default function GroupForm({group,onClose,onSaved}:{group?:Group;onClose:()=>void;onSaved:(saved:Group)=>void}){
  const teachers=useLoad(listOwnTeachers,'teachers');
  const [values,setValues]=useState({name:group?.name??'',teacher:String(group?.teacher.id??''),
    cycle:(group?.school_cycle??'PRIMAIRE') as Cycle,grade:String(group?.school_grade??'')});
  const [errors,setErrors]=useState<Partial<Record<Name,string>>>({});
  const [failure,setFailure]=useState('');
  const [busy,setBusy]=useState(false);
  const locked=!!group?.children_count;
  // Active teachers, plus the current one even if deactivated since.
  const options=teachers.data?.filter(t=>t.is_active||t.id===group?.teacher.id);

  function set(patch:Partial<typeof values>){
    setValues(current=>({...current,...patch}));
    setErrors(current=>({...current,...Object.fromEntries(Object.keys(patch).map(key=>[key,undefined]))}));
  }

  async function submit(event:FormEvent<HTMLFormElement>){
    event.preventDefault();
    const form=event.currentTarget;
    const name=values.name.trim();
    const found:Partial<Record<Name,string>>={};
    if(!name)found.name='Ce champ est obligatoire.';
    if(!values.teacher)found.teacher='Choisissez un enseignant.';
    if(!values.grade)found.grade='Choisissez un niveau.';
    setErrors(found);setFailure('');
    const first=Object.keys(found)[0];
    if(first){(form.elements.namedItem(first) as HTMLElement).focus();return}
    setBusy(true);
    const data={name,teacher_id:Number(values.teacher),school_cycle:values.cycle,school_grade:Number(values.grade)};
    try{onSaved(group?await updateGroup(group.id,data):await createGroup(data))}
    catch(error){
      if(errorCode(error)==='group_name_taken')setErrors({name:groupError(error)});
      else if(errorCode(error)==='invalid_teacher'){setErrors({teacher:groupError(error)});teachers.reload()}
      else setFailure(groupError(error));
      setBusy(false);
    }
  }

  const field=(name:Name)=>({id:`group-${name}`,name,'aria-invalid':!!errors[name],'aria-describedby':`group-${name}-help`,
    className:`field bg-white disabled:bg-slate-100 ${errors[name]?'!border-red-600':''}`});
  const label=(name:Name,text:string)=><label htmlFor={`group-${name}`} className="font-semibold text-navy-dark">{text}</label>;
  const help=(name:Name,hint='')=><p id={`group-${name}-help`} className={`mt-1 text-sm ${errors[name]?'text-red-700':'text-slate-500'}`}>{errors[name]||hint}</p>;

  return(<Modal title={group?'Modifier le groupe':'Créer un groupe'} onClose={onClose} busy={busy}>
    <form noValidate onSubmit={submit} className="mt-5 grid gap-4 sm:grid-cols-2">
      <div className="sm:col-span-2">{label('name','Nom du groupe')}
        <input {...field('name')} maxLength={100} required autoComplete="off" value={values.name} onChange={e=>set({name:e.target.value})}/>{help('name')}</div>
      <div className="sm:col-span-2">{label('teacher','Enseignant')}
        <select {...field('teacher')} required disabled={!options} value={options?values.teacher:''} onChange={e=>set({teacher:e.target.value})}>
          <option value="">{options?'Choisir un enseignant…':teachers.failure?'Liste indisponible':'Chargement…'}</option>
          {options?.map(t=><option key={t.id} value={t.id}>{t.full_name} ({t.email}){t.is_active?'':' — inactif'}</option>)}</select>
        {help('teacher',options?.length===0?'Aucun enseignant actif. Demandez à l’administrateur d’en affecter un à votre établissement.':'')}
        {teachers.failure&&<button type="button" className="font-semibold text-navy underline" onClick={teachers.reload}>Réessayer</button>}</div>
      <div>{label('cycle','Cycle scolaire')}
        <select {...field('cycle')} disabled={locked} value={values.cycle} onChange={e=>set({cycle:e.target.value as Cycle,grade:''})}>
          {CYCLES.map(cycle=><option key={cycle.value} value={cycle.value}>{cycle.label}</option>)}</select>{help('cycle')}</div>
      <div>{label('grade','Niveau')}
        <select {...field('grade')} required disabled={locked} value={values.grade} onChange={e=>set({grade:e.target.value})}>
          <option value="">Choisir…</option>{yearsOf(values.cycle).map(year=><option key={year} value={year}>{levelLabel(values.cycle,year)}</option>)}</select>{help('grade')}</div>
      {locked&&<p className="text-sm text-slate-500 sm:col-span-2">Le niveau ne peut changer que lorsque le groupe est vide.</p>}
      {failure&&<p role="alert" className="text-red-700 sm:col-span-2">{failure}</p>}
      <div className="flex flex-col-reverse gap-3 sm:col-span-2 sm:flex-row sm:justify-end">
        <button type="button" className={secondaryButton} disabled={busy} onClick={onClose}>Annuler</button>
        <button type="submit" className="btn justify-center disabled:opacity-60" disabled={busy}>{busy?'Enregistrement…':group?'Enregistrer':'Créer le groupe'}</button>
      </div>
    </form>
  </Modal>);
}
