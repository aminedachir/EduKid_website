import {FormEvent,useState} from 'react';
import axios from 'axios';
import {CYCLES,Cycle,levelCode,yearsOf} from '../../../api/children';
import {createSubject,Subject,updateSubject} from '../../../api/subjects';
import Modal,{secondaryButton} from '../../../components/admin/Modal';
import {errorMessage} from './errors';

export default function SubjectForm({subject,onClose,onSaved}:{subject?:Subject;onClose:()=>void;onSaved:(saved:Subject)=>void}){
  const [name,setName]=useState(subject?.name??'');
  const [description,setDescription]=useState(subject?.description??'');
  const [codes,setCodes]=useState(()=>new Set(subject?.levels.map(l=>levelCode(l.school_cycle,l.school_grade))));
  const [nameError,setNameError]=useState('');
  const [failure,setFailure]=useState('');
  const [busy,setBusy]=useState(false);

  const codesOf=(cycle:Cycle)=>yearsOf(cycle).map(grade=>levelCode(cycle,grade));
  function select(list:string[],checked:boolean){
    setCodes(current=>{
      const next=new Set(current);
      list.forEach(code=>checked?next.add(code):next.delete(code));
      return next;
    });
  }

  async function submit(event:FormEvent<HTMLFormElement>){
    event.preventDefault();
    const field=event.currentTarget.elements.namedItem('name') as HTMLInputElement;
    setFailure('');
    if(!name.trim()){setNameError('Ce champ est obligatoire.');field.focus();return}
    setNameError('');setBusy(true);
    const data={name:name.trim(),description:description.trim()||null,
      levels:CYCLES.flatMap(({value})=>yearsOf(value).filter(grade=>codes.has(levelCode(value,grade)))
        .map(grade=>({school_cycle:value,school_grade:grade})))};
    try{onSaved(subject?await updateSubject(subject.id,data):await createSubject(data))}
    catch(error){
      if(axios.isAxiosError(error)&&error.response?.data?.error==='subject_name_taken')
        setNameError('Une matière porte déjà ce nom (les majuscules, accents et espaces ne comptent pas).');
      else setFailure(errorMessage(error));
      setBusy(false);
    }
  }

  return(<Modal title={subject?'Modifier la matière':'Ajouter une matière'} onClose={onClose} busy={busy}>
    <form noValidate onSubmit={submit} className="mt-5 grid gap-4">
      <div>
        <label htmlFor="name" className="font-semibold text-navy-dark">Nom de la matière</label>
        <input id="name" name="name" value={name} maxLength={100} required autoComplete="off"
          aria-invalid={!!nameError} aria-describedby="name-help"
          onChange={e=>{setName(e.target.value);setNameError('')}} className={`field ${nameError?'!border-red-600':''}`}/>
        <p id="name-help" role={nameError?'alert':undefined} className="mt-1 text-sm text-red-700">{nameError}</p>
      </div>
      <div>
        <label htmlFor="description" className="font-semibold text-navy-dark">Description<span className="font-normal text-slate-500"> (facultatif)</span></label>
        <textarea id="description" rows={3} maxLength={500} value={description} onChange={e=>setDescription(e.target.value)} className="field"/>
      </div>
      <fieldset>
        <legend className="font-semibold text-navy-dark">Niveaux scolaires<span className="font-normal text-slate-500"> (facultatif)</span></legend>
        <div className="mt-2 grid gap-3">{CYCLES.map(({value,label})=>{
          const all=codesOf(value).every(code=>codes.has(code));
          return(<div key={value} role="group" aria-label={label} className="rounded-2xl border border-navy/10 p-3">
            <div className="flex items-center justify-between gap-2">
              <span className="font-semibold text-navy">{label}</span>
              <button type="button" onClick={()=>select(codesOf(value),!all)} className="rounded-full px-3 py-1 text-sm font-semibold text-navy underline">
                {all?'Tout retirer':'Tout sélectionner'}</button>
            </div>
            <div className="mt-2 flex flex-wrap gap-2">{codesOf(value).map(code=><label key={code}
              className="flex min-h-[2.75rem] cursor-pointer items-center gap-2 rounded-full border border-navy/20 px-4 has-[:checked]:border-leaf has-[:checked]:bg-leaf-soft">
              <input type="checkbox" checked={codes.has(code)} onChange={e=>select([code],e.target.checked)} className="h-4 w-4 accent-[#0E8A5F]"/>
              <span className="font-semibold text-navy-dark">{code}</span></label>)}</div>
          </div>);
        })}</div>
      </fieldset>
      {failure&&<p role="alert" className="text-red-700">{failure}</p>}
      <div className="flex flex-col-reverse gap-3 sm:flex-row sm:justify-end">
        <button type="button" className={secondaryButton} disabled={busy} onClick={onClose}>Annuler</button>
        <button type="submit" className="btn justify-center disabled:opacity-60" disabled={busy}>{busy?'Enregistrement…':subject?'Enregistrer':'Créer la matière'}</button>
      </div>
    </form>
  </Modal>);
}
