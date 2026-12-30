import {FormEvent,useEffect,useState} from 'react';
import {errorMessage} from '../hospitals/errors';
import {secondaryButton} from '../../../components/admin/Modal';

export type Field={name:string;label:string;max:number;required?:boolean;type?:string;multiline?:boolean;
  check?:(value:string)=>string|undefined};

/** Text fields with validation, save, cancel (back to the saved values) and feedback. */
export default function EditForm({fields,saved,onSave}:{fields:Field[];saved:Record<string,string>;
  onSave:(values:Record<string,string>)=>Promise<void>}){
  const [values,setValues]=useState(saved);
  const [errors,setErrors]=useState<Record<string,string>>({});
  const [message,setMessage]=useState<{ok:boolean;text:string}>();
  const [busy,setBusy]=useState(false);
  // Show what the server actually stored (it may normalise a value).
  const stored=JSON.stringify(saved);
  useEffect(()=>{setValues(JSON.parse(stored))},[stored]);
  const dirty=fields.some(f=>values[f.name]!==saved[f.name]);

  async function submit(event:FormEvent){
    event.preventDefault();
    const clean=Object.fromEntries(fields.map(f=>[f.name,values[f.name].trim()]));
    const found:Record<string,string>={};
    for(const f of fields){
      const value=clean[f.name];
      const problem=!value?(f.required?'Ce champ est obligatoire.':undefined):f.check?.(value);
      if(problem)found[f.name]=problem;
    }
    setErrors(found);setMessage(undefined);
    if(Object.keys(found).length)return;
    setBusy(true);
    try{
      await onSave(clean);
      setMessage({ok:true,text:'Modifications enregistrées.'});
    }catch(error){setMessage({ok:false,text:errorMessage(error)})}
    finally{setBusy(false)}
  }
  function cancel(){setValues(saved);setErrors({});setMessage(undefined)}

  return(<form noValidate onSubmit={submit} className="grid gap-4">
    {fields.map(f=>{
      const props={id:f.name,className:'field',maxLength:f.max,value:values[f.name],required:f.required,disabled:busy,
        'aria-invalid':!!errors[f.name],'aria-describedby':errors[f.name]?`${f.name}-error`:undefined,
        onChange:(e:{target:{value:string}})=>{setValues({...values,[f.name]:e.target.value});setMessage(undefined)}};
      return(<div key={f.name}>
        <label htmlFor={f.name} className="font-semibold text-navy-dark">{f.label}{!f.required&&<span className="font-light text-slate-500"> (facultatif)</span>}</label>
        {f.multiline?<textarea {...props} rows={3}/>:<input {...props} type={f.type??'text'}/>}
        {errors[f.name]&&<p id={`${f.name}-error`} className="mt-1 text-sm text-red-700">{errors[f.name]}</p>}
      </div>);
    })}
    {message&&<p role={message.ok?'status':'alert'} className={message.ok?'font-semibold text-leaf-dark':'text-red-700'}>{message.text}</p>}
    <div className="flex flex-col gap-3 sm:flex-row sm:justify-end">
      <button type="button" className={secondaryButton} disabled={busy||!dirty} onClick={cancel}>Annuler</button>
      <button type="submit" className="btn justify-center disabled:opacity-60" disabled={busy||!dirty}>{busy?'Enregistrement…':'Enregistrer'}</button>
    </div>
  </form>);
}
