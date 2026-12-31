import {FormEvent,useState} from 'react';
import {Eye,EyeOff} from 'lucide-react';
import {createTeacher,Teacher,updateTeacher} from '../../../api/teachers';
import {listSubjects,Subject} from '../../../api/subjects';
import {CATEGORIES,TEACHING_CYCLES,TeacherCategory} from '../../../api/teaching';
import type {Cycle} from '../../../api/children';
import {LoadFailed,useLoad} from '../../hospital/groups/shared';
import Modal,{secondaryButton} from '../../../components/admin/Modal';
import {errorCode,errorMessage} from './errors';
import HospitalSelect from './HospitalSelect';

type Name='full_name'|'email'|'temporary_password'|'specialization';
type Field={name:Name;label:string;max:number;required?:boolean;type?:string;autoComplete?:string;hint?:string};

const FIELDS:Field[]=[
  {name:'full_name',label:'Nom complet',max:150,required:true},
  {name:'email',label:'Adresse e-mail',max:254,required:true,type:'email',hint:'Elle sert à la connexion.'},
  {name:'temporary_password',label:'Mot de passe',max:1024,required:true,type:'password',autoComplete:'new-password',hint:'Au moins 8 caractères. Communiquez-le à l’enseignant.'},
  {name:'specialization',label:'Spécialité',max:150}];

function check({name,required,max}:Field,value:string){
  const text=name==='temporary_password'?value:value.trim();
  if(required&&!text)return 'Ce champ est obligatoire.';
  if(text.length>max)return `${max} caractères au maximum.`;
  if(name==='email'&&!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(text))return 'Saisissez une adresse e-mail valide.';
  if(name==='temporary_password'&&text.length<8)return 'Au moins 8 caractères.';
  return '';
}

type Choice='teaching_cycle'|'teacher_category'|'teaching_subject_id';

// The list is paginated by the server: read every page.
async function activeSubjects(signal:AbortSignal){
  const found:Subject[]=[];
  for(let page=1;;page++){
    const data=await listSubjects('','active',page,signal);
    found.push(...data.items);
    if(!data.items.length||found.length>=data.total)return found;
  }
}

export default function TeacherForm({teacher,onClose,onSaved}:{teacher?:Teacher;onClose:()=>void;onSaved:(saved:Teacher)=>void}){
  const fields=teacher?FIELDS.filter(field=>field.name!=='temporary_password'):FIELDS;
  const [values,setValues]=useState<Record<Name,string>>({full_name:teacher?.user.full_name??'',
    email:teacher?.user.email??'',temporary_password:'',specialization:teacher?.specialization??''});
  const [hospitalId,setHospitalId]=useState(String(teacher?.hospital_id??''));
  const [errors,setErrors]=useState<Partial<Record<Name|Choice|'hospital_id',string>>>({});
  const [cycle,setCycle]=useState<Cycle|''>(teacher?.teaching_cycle??'');
  const [category,setCategory]=useState<TeacherCategory|''>(teacher?.teacher_category??'');
  const [subjectId,setSubjectId]=useState(String(teacher?.teaching_subject_id??''));
  const subjects=useLoad(activeSubjects,'teacher-subjects');
  const secondary=cycle==='CEM'||cycle==='LYCEE';
  const offered:{id:number;name:string}[]=(subjects.data??[]).filter(s=>s.levels.some(l=>l.school_cycle===cycle));
  // A teacher keeps a subject that was deactivated since.
  const kept=teacher?.teaching_cycle===cycle?teacher.teaching_subject:null;
  if(kept&&!offered.some(s=>s.id===kept.id))offered.push(kept);
  const [failure,setFailure]=useState('');
  const [busy,setBusy]=useState(false);
  const [visible,setVisible]=useState(false);

  async function submit(event:FormEvent<HTMLFormElement>){
    event.preventDefault();
    const form=event.currentTarget;
    const found=Object.fromEntries(fields.map(field=>[field.name,check(field,values[field.name])]).filter(([,message])=>message));
    if(!cycle)found.teaching_cycle='Choisissez un cycle.';
    if(cycle==='PRIMAIRE'&&!category)found.teacher_category='Choisissez une catégorie.';
    if(secondary&&!offered.some(s=>String(s.id)===subjectId))found.teaching_subject_id='Choisissez une matière.';
    if(!hospitalId)found.hospital_id='Choisissez un établissement.';
    setErrors(found);setFailure('');
    const first=Object.keys(found)[0];
    if(first){(form.elements.namedItem(first) as HTMLInputElement|null)?.focus();return}
    setBusy(true);
    const data={full_name:values.full_name.trim(),email:values.email.trim(),specialization:values.specialization.trim()||null,
      hospital_id:Number(hospitalId),teaching_cycle:cycle||null,
      teacher_category:cycle==='PRIMAIRE'&&category?category:null,
      teaching_subject_id:secondary?Number(subjectId):null};
    try{
      onSaved(teacher?await updateTeacher(teacher.id,data)
        :await createTeacher({...data,temporary_password:values.temporary_password}));
    }catch(error){
      if(errorCode(error)==='email_taken')setErrors({email:'Un compte utilise déjà cette adresse e-mail.'});
      else if(errorCode(error)==='invalid_hospital')setErrors({hospital_id:'Cet hôpital n’existe plus ou est désactivé. Choisissez-en un autre.'});
      else if(errorCode(error)==='teacher_has_groups')setErrors({hospital_id:'Cet enseignant a encore des groupes. Son établissement doit d’abord les confier à un autre enseignant ou les supprimer.'});
      else if(errorCode(error)==='invalid_subject'||errorCode(error)==='level_unsupported')setErrors({teaching_subject_id:'Cette matière n’est plus disponible pour ce cycle.'});
      else setFailure(errorMessage(error));
      setBusy(false);
    }
  }

  return(<Modal title={teacher?'Modifier l’enseignant':'Ajouter un enseignant'} onClose={onClose} busy={busy}>
    <form noValidate onSubmit={submit} className="mt-5 grid gap-4">
      {fields.map(({name,label,max,required,type='text',autoComplete='off',hint})=>{
        const password=name==='temporary_password';
        return(<div key={name}>
          <label htmlFor={name} className="font-semibold text-navy-dark">{label}{!required&&<span className="font-normal text-slate-500"> (facultatif)</span>}</label>
          <div className="relative">
            <input id={name} name={name} type={password&&visible?'text':type} value={values[name]} maxLength={max} required={required}
              autoComplete={autoComplete} aria-invalid={!!errors[name]} aria-describedby={`${name}-help`}
              onChange={e=>{setValues({...values,[name]:e.target.value});setErrors({...errors,[name]:undefined})}}
              className={`field ${password?'pr-12':''} ${errors[name]?'!border-red-600':''}`}/>
            {password&&<button type="button" aria-label={visible?'Masquer le mot de passe':'Afficher le mot de passe'} onClick={()=>setVisible(!visible)}
              className="absolute inset-y-0 right-1 flex items-center px-2 text-navy">{visible?<EyeOff aria-hidden size={18}/>:<Eye aria-hidden size={18}/>}</button>}
          </div>
          <p id={`${name}-help`} className={`mt-1 text-sm ${errors[name]?'text-red-700':'text-slate-500'}`}>{errors[name]||hint}</p>
        </div>);
      })}
      <HospitalSelect value={hospitalId} current={teacher?.hospital??null} error={errors.hospital_id}
        onChange={value=>{setHospitalId(value);setErrors({...errors,hospital_id:undefined})}}/>
      <label className="font-semibold text-navy-dark">Cycle d’enseignement
        <select name="teaching_cycle" value={cycle} aria-invalid={!!errors.teaching_cycle} className="field bg-white"
          onChange={e=>{setCycle(e.target.value as Cycle|'');setCategory('');setSubjectId('');setErrors({})}}>
          <option value="">Choisir un cycle…</option>
          {Object.entries(TEACHING_CYCLES).map(([value,label])=><option key={value} value={value}>{label}</option>)}
        </select>
        {errors.teaching_cycle&&<span className="block text-sm font-normal text-red-700">{errors.teaching_cycle}</span>}</label>
      {cycle==='PRIMAIRE'&&<label className="font-semibold text-navy-dark">Catégorie
        <select name="teacher_category" value={category} aria-invalid={!!errors.teacher_category} className="field bg-white"
          onChange={e=>{setCategory(e.target.value as TeacherCategory|'');setErrors({...errors,teacher_category:undefined})}}>
          <option value="">Choisir une catégorie…</option>
          {Object.entries(CATEGORIES).map(([value,label])=><option key={value} value={value}>{label}</option>)}
        </select>
        {errors.teacher_category&&<span className="block text-sm font-normal text-red-700">{errors.teacher_category}</span>}</label>}
      {secondary&&(subjects.failure?<LoadFailed text="Impossible de charger les matières." retry={subjects.reload}/>
        :<label className="font-semibold text-navy-dark">Matière enseignée
        <select name="teaching_subject_id" value={subjectId} disabled={!subjects.data} aria-invalid={!!errors.teaching_subject_id} className="field bg-white"
          onChange={e=>{setSubjectId(e.target.value);setErrors({...errors,teaching_subject_id:undefined})}}>
          <option value="">{subjects.data?'Choisir une matière…':'Chargement…'}</option>
          {offered.map(s=><option key={s.id} value={s.id}>{s.name}</option>)}
        </select>
        {errors.teaching_subject_id&&<span className="block text-sm font-normal text-red-700">{errors.teaching_subject_id}</span>}</label>)}
      {failure&&<p role="alert" className="text-red-700">{failure}</p>}
      <div className="flex flex-col-reverse gap-3 sm:flex-row sm:justify-end">
        <button type="button" className={secondaryButton} disabled={busy} onClick={onClose}>Annuler</button>
        <button type="submit" className="btn justify-center disabled:opacity-60" disabled={busy}>{busy?'Enregistrement…':teacher?'Enregistrer':'Créer le compte'}</button>
      </div>
    </form>
  </Modal>);
}
