import {FormEvent,useState} from 'react';
import {Eye,EyeOff} from 'lucide-react';
import {createHospital,Hospital,updateHospital} from '../../../api/hospitals';
import Modal,{secondaryButton} from '../../../components/admin/Modal';
import {errorCode,errorMessage} from './errors';

type Name='institution_name'|'full_name'|'email'|'temporary_password'|'phone'|'address';
type Field={name:Name;label:string;max:number;required?:boolean;type?:string;autoComplete?:string;hint?:string};

const FIELDS:Field[]=[
  {name:'institution_name',label:'Nom de l’établissement',max:200,required:true},
  {name:'full_name',label:'Nom du responsable',max:150,required:true},
  {name:'email',label:'Adresse e-mail',max:254,required:true,type:'email',hint:'Elle sert à la connexion.'},
  {name:'temporary_password',label:'Mot de passe',max:1024,required:true,type:'password',autoComplete:'new-password',hint:'Au moins 8 caractères. Communiquez-le au responsable.'},
  {name:'phone',label:'Téléphone',max:30,type:'tel'},
  {name:'address',label:'Adresse (commune, wilaya)',max:300}];

function check({name,required,max}:Field,value:string){
  const text=name==='temporary_password'?value:value.trim();
  if(required&&!text)return 'Ce champ est obligatoire.';
  if(text.length>max)return `${max} caractères au maximum.`;
  if(name==='email'&&!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(text))return 'Saisissez une adresse e-mail valide.';
  if(name==='temporary_password'&&text.length<8)return 'Au moins 8 caractères.';
  return '';
}

export default function HospitalForm({hospital,onClose,onSaved}:{hospital?:Hospital;onClose:()=>void;onSaved:(saved:Hospital)=>void}){
  const fields=hospital?FIELDS.filter(field=>field.name!=='temporary_password'):FIELDS;
  const [values,setValues]=useState<Record<Name,string>>({institution_name:hospital?.institution_name??'',
    full_name:hospital?.user.full_name??'',email:hospital?.user.email??'',temporary_password:'',
    phone:hospital?.phone??'',address:hospital?.address??''});
  const [errors,setErrors]=useState<Partial<Record<Name,string>>>({});
  const [failure,setFailure]=useState('');
  const [busy,setBusy]=useState(false);
  const [visible,setVisible]=useState(false);

  async function submit(event:FormEvent<HTMLFormElement>){
    event.preventDefault();
    const form=event.currentTarget;
    const found=Object.fromEntries(fields.map(field=>[field.name,check(field,values[field.name])]).filter(([,message])=>message));
    setErrors(found);setFailure('');
    const first=Object.keys(found)[0];
    if(first){(form.elements.namedItem(first) as HTMLInputElement).focus();return}
    setBusy(true);
    const data={institution_name:values.institution_name.trim(),full_name:values.full_name.trim(),
      email:values.email.trim(),phone:values.phone.trim()||null,address:values.address.trim()||null};
    try{
      onSaved(hospital?await updateHospital(hospital.id,data)
        :await createHospital({...data,temporary_password:values.temporary_password}));
    }catch(error){
      if(errorCode(error)==='email_taken')setErrors({email:'Un compte utilise déjà cette adresse e-mail.'});
      else setFailure(errorMessage(error));
      setBusy(false);
    }
  }

  return(<Modal title={hospital?'Modifier l’hôpital':'Ajouter un hôpital'} onClose={onClose} busy={busy}>
    <form noValidate onSubmit={submit} className="mt-5 grid gap-4 sm:grid-cols-2">
      {fields.map(({name,label,max,required,type='text',autoComplete='off',hint})=>{
        const password=name==='temporary_password';
        return(<div key={name} className={name==='institution_name'||name==='address'?'sm:col-span-2':''}>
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
      {failure&&<p role="alert" className="text-red-700 sm:col-span-2">{failure}</p>}
      <div className="flex flex-col-reverse gap-3 sm:col-span-2 sm:flex-row sm:justify-end">
        <button type="button" className={secondaryButton} disabled={busy} onClick={onClose}>Annuler</button>
        <button type="submit" className="btn justify-center disabled:opacity-60" disabled={busy}>{busy?'Enregistrement…':hospital?'Enregistrer':'Créer le compte'}</button>
      </div>
    </form>
  </Modal>);
}
