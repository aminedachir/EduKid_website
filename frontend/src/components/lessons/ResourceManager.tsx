import {FormEvent,useState} from 'react';
import {Pencil,Trash2} from 'lucide-react';
import type {ContentApi,LessonContent,Resource,ResourceKind} from '../../api/lessonContent';
import type {LessonFormat} from '../../api/lessons';
import Modal,{secondaryButton} from '../admin/Modal';
import {contentError} from './errors';
import {formatSize,KINDS} from './LessonView';

const MB=1024*1024;
const FILES={pdf:{accept:'.pdf,application/pdf',max:10},image:{accept:'.png,.jpg,.jpeg,.webp,image/png,image/jpeg,image/webp',max:5}};
const isFile=(kind:ResourceKind):kind is 'pdf'|'image'=>kind==='pdf'||kind==='image';
const icon='grid h-11 w-11 place-items-center rounded-full text-navy hover:bg-navy-soft';

function AddForm({client,kinds,onChanged}:{client:ContentApi;kinds:ResourceKind[];onChanged:(content:LessonContent)=>void}){
  const [kind,setKind]=useState<ResourceKind>(kinds[0]);
  const [name,setName]=useState('');
  const [address,setAddress]=useState('');
  const [file,setFile]=useState<File>();
  const [round,setRound]=useState(0); // a new key empties the file input
  const [busy,setBusy]=useState(false);
  const [failure,setFailure]=useState('');

  async function submit(event:FormEvent){
    event.preventDefault();
    if(!name.trim()){setFailure('Donnez un nom à la ressource.');return}
    if(isFile(kind)){
      if(!file){setFailure('Choisissez un fichier.');return}
      if(file.size>FILES[kind].max*MB){setFailure(`Ce fichier dépasse ${FILES[kind].max} Mo.`);return}
    }else if(!/^https?:\/\/\S+$/i.test(address.trim())){setFailure('Saisissez une adresse complète commençant par http:// ou https://.');return}
    setFailure('');setBusy(true);
    try{
      onChanged(isFile(kind)?await client.addFile(name.trim(),file!):await client.addLink(kind,name.trim(),address.trim()));
      setName('');setAddress('');setFile(undefined);setRound(n=>n+1);
    }catch(error){setFailure(contentError(error))}
    setBusy(false);
  }

  return(<form noValidate onSubmit={submit} className="grid gap-4 rounded-3xl border border-navy/10 bg-white p-5 sm:grid-cols-2">
    <h2 className="!text-xl sm:col-span-2">Ajouter une ressource</h2>
    <label className="font-semibold text-navy-dark">Type
      <select value={kind} onChange={e=>{setKind(e.target.value as ResourceKind);setFile(undefined);setRound(n=>n+1);setFailure('')}} className="field bg-white">
        {kinds.map(value=><option key={value} value={value}>{KINDS[value].label}</option>)}</select></label>
    <label className="font-semibold text-navy-dark">Nom
      <input value={name} maxLength={150} onChange={e=>setName(e.target.value)} className="field" autoComplete="off"/></label>
    {isFile(kind)?<label className="min-w-0 font-semibold text-navy-dark sm:col-span-2">Fichier ({FILES[kind].max} Mo au maximum)
      <input key={round} type="file" accept={FILES[kind].accept} onChange={e=>setFile(e.target.files?.[0])} className="field"/></label>
    :<label className="font-semibold text-navy-dark sm:col-span-2">Adresse
      <input type="url" value={address} maxLength={2000} placeholder="https://" onChange={e=>setAddress(e.target.value)} className="field"/></label>}
    {failure&&<p role="alert" className="!text-red-700 sm:col-span-2">{failure}</p>}
    <div className="sm:col-span-2"><button type="submit" className="btn justify-center disabled:opacity-60" disabled={busy}>{busy?'Envoi…':'Ajouter'}</button></div>
  </form>);
}

function ResourceDialog({client,resource,remove,onClose,onChanged}:{client:ContentApi;resource:Resource;remove:boolean;
  onClose:()=>void;onChanged:(content:LessonContent)=>void}){
  const [name,setName]=useState(resource.name);
  const [address,setAddress]=useState(resource.url??'');
  const [busy,setBusy]=useState(false);
  const [failure,setFailure]=useState('');
  async function submit(event:FormEvent){
    event.preventDefault();
    if(!remove&&!name.trim()){setFailure('Donnez un nom à la ressource.');return}
    setBusy(true);setFailure('');
    try{
      onChanged(remove?await client.remove(resource.id)
        :await client.update(resource.id,{name:name.trim(),...(resource.url!==null?{url:address.trim()}:{})}));
      onClose();
    }catch(error){setFailure(contentError(error));setBusy(false)}
  }
  return(<Modal title={remove?'Supprimer cette ressource ?':'Modifier la ressource'} onClose={onClose} busy={busy}>
    <form noValidate onSubmit={submit} className="mt-4 grid gap-4">
      {remove?<p className="break-words"><span className="font-semibold text-navy-dark">{resource.name}</span> sera définitivement supprimée de la leçon.</p>:<>
        <label className="font-semibold text-navy-dark">Nom<input value={name} maxLength={150} onChange={e=>setName(e.target.value)} className="field"/></label>
        {resource.url!==null&&<label className="font-semibold text-navy-dark">Adresse<input type="url" value={address} maxLength={2000} onChange={e=>setAddress(e.target.value)} className="field"/></label>}
      </>}
      {failure&&<p role="alert" className="!text-red-700">{failure}</p>}
      <div className="flex flex-col-reverse gap-3 sm:flex-row sm:justify-end">
        <button type="button" className={secondaryButton} disabled={busy} onClick={onClose}>Annuler</button>
        <button type="submit" className="btn justify-center disabled:opacity-60" disabled={busy}>{busy?'Veuillez patienter…':remove?'Supprimer':'Enregistrer'}</button>
      </div>
    </form>
  </Modal>);
}

// The kinds of resource each lesson format accepts; the server enforces the same.
const ACCEPTED:Record<LessonFormat,ResourceKind[]>={pdf:['pdf','image','link'],video:['video','image','link'],text:['image','link']};

export default function ResourceManager({client,format,resources,onChanged}:{client:ContentApi;format:LessonFormat|null;resources:Resource[];
  onChanged:(content:LessonContent)=>void}){
  const [dialog,setDialog]=useState<{resource:Resource;remove:boolean}>();
  return(<div className="grid gap-4">
    {resources.length?<ul className="grid gap-3">{resources.map(resource=>{const {label,icon:Icon}=KINDS[resource.kind];
      return(<li key={resource.id} className="flex items-center gap-3 rounded-3xl border border-navy/10 bg-white p-4">
        <Icon aria-hidden className="shrink-0 text-leaf-dark"/>
        <div className="min-w-0 flex-1"><p className="break-words font-semibold !text-navy-dark">{resource.name}</p>
          <p className="break-all text-sm text-slate-500">{label}{resource.size!==null?`, ${formatSize(resource.size)}`:`, ${resource.url}`}</p></div>
        <button type="button" className={icon} title="Modifier" aria-label={`Modifier : ${resource.name}`} onClick={()=>setDialog({resource,remove:false})}><Pencil aria-hidden size={18}/></button>
        <button type="button" className={icon} title="Supprimer" aria-label={`Supprimer : ${resource.name}`} onClick={()=>setDialog({resource,remove:true})}><Trash2 aria-hidden size={18}/></button>
      </li>)})}</ul>:<p>Aucune ressource pour le moment.</p>}
    <AddForm key={format??'any'} client={client} kinds={format?ACCEPTED[format]:Object.keys(KINDS) as ResourceKind[]} onChanged={onChanged}/>
    {dialog&&<ResourceDialog client={client} {...dialog} onClose={()=>setDialog(undefined)} onChanged={onChanged}/>}
  </div>);
}
