import {useEffect,useState} from 'react';
import {useSearchParams} from 'react-router-dom';
import {Pencil,Plus,Trash2,X} from 'lucide-react';
import {Assignment,listAssignments,PER_PAGE,removeAssignment} from '../../../api/assignments';
import {levelCode} from '../../../api/children';
import {listSubjects,Subject} from '../../../api/subjects';
import Modal,{secondaryButton} from '../../../components/admin/Modal';
import AssignmentRows from '../../../components/assignments/AssignmentRows';
import Pager from '../../../components/assignments/Pager';
import {assignmentError,LevelFilter} from '../../../components/assignments/shared';
import {LoadFailed,select,useLoad} from '../../hospital/groups/shared';
import AssignmentForm from './AssignmentForm';

type Dialog={type:'create'}|{type:'edit'|'remove';item:Assignment};

async function allSubjects(signal:AbortSignal){
  const found:Subject[]=[];
  for(let page=1;;page++){
    const data=await listSubjects('','all',page,signal);
    found.push(...data.items);
    if(!data.items.length||found.length>=data.total)return found;
  }
}

export default function Assignments(){
  // ?enseignant=<id> comes from a teacher's record.
  const [url,setUrl]=useSearchParams();
  const teacherId=Number(url.get('enseignant'))||undefined;
  const [search,setSearch]=useState('');
  const [filter,setFilter]=useState({q:'',subjectId:'',level:'',page:1});
  const [dialog,setDialog]=useState<Dialog>();
  const [notice,setNotice]=useState('');
  const subjects=useLoad(allSubjects,'subjects');
  const list=useLoad(signal=>listAssignments({...filter,teacherId},signal),JSON.stringify([filter,teacherId]));

  useEffect(()=>{ // wait for a pause in typing before searching
    const timer=setTimeout(()=>setFilter(f=>f.q===search.trim()?f:{...f,q:search.trim(),page:1}),300);
    return()=>clearTimeout(timer);
  },[search]);
  // The last row of a page may have been removed.
  useEffect(()=>{if(list.data&&!list.data.items.length&&list.data.page>1)setFilter(f=>({...f,page:list.data!.page-1}))},[list.data]);

  const change=(part:Partial<typeof filter>)=>setFilter(f=>({...f,page:1,...part}));
  const filtered=!!(filter.q||filter.subjectId||filter.level||teacherId);
  const reset=()=>{setSearch('');setFilter({q:'',subjectId:'',level:'',page:1});setUrl({})};
  function saved(message:string){setDialog(undefined);setNotice(message);list.reload()}

  const actions=(item:Assignment)=>{
    const name=`${item.teacher.full_name}, ${item.subject.name}, ${levelCode(item.school_cycle,item.school_grade)}`;
    return(<div className="flex justify-end gap-1">
      {([['Modifier',Pencil,'edit'],['Retirer',Trash2,'remove']] as const).map(([label,Icon,type])=>
        <button key={type} type="button" title={label} aria-label={`${label} : ${name}`} onClick={()=>{setNotice('');setDialog({type,item})}}
          className="grid h-11 w-11 place-items-center rounded-full text-navy hover:bg-navy-soft"><Icon aria-hidden size={18}/></button>)}
    </div>);
  };

  return(<div className="grid gap-5">
    <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
      <p>Choisissez les matières et les niveaux de chaque enseignant.</p>
      <button type="button" className="btn shrink-0 justify-center gap-2" onClick={()=>{setNotice('');setDialog({type:'create'})}}><Plus aria-hidden size={18}/>Affecter une matière</button>
    </div>
    <p role="status" className={notice?'rounded-2xl border border-leaf/30 bg-leaf-soft px-4 py-3 !text-leaf-dark':'sr-only'}>{notice}</p>
    <div className="flex flex-col gap-3 rounded-3xl border border-navy/10 bg-white p-4 md:flex-row md:flex-wrap md:items-center">
      <input type="search" aria-label="Rechercher un enseignant" placeholder="Nom ou e-mail de l’enseignant" maxLength={200}
        value={search} onChange={e=>setSearch(e.target.value)} className={`${select} flex-1 md:basis-64`}/>
      <select aria-label="Matière" value={filter.subjectId} onChange={e=>change({subjectId:e.target.value})} className={`${select} md:max-w-xs`}>
        <option value="">Toutes les matières</option>
        {subjects.data?.map(s=><option key={s.id} value={s.id}>{s.name}</option>)}
      </select>
      <LevelFilter value={filter.level} onChange={level=>change({level})}/>
      {filtered&&<button type="button" className={secondaryButton} onClick={reset}><X aria-hidden size={18}/>Effacer les filtres</button>}
    </div>
    {teacherId&&<p className="text-sm">Affichage limité à un enseignant{list.data?.items[0]?` : ${list.data.items[0].teacher.full_name}`:''}.</p>}
    {list.failure?<LoadFailed text="Impossible de charger les affectations." retry={list.reload}/>
    :!list.data?<p role="status">Chargement des affectations…</p>
    :!list.data.total?<p className="rounded-3xl border border-navy/10 bg-white px-6 py-12 text-center">{filtered?'Aucune affectation ne correspond à ces filtres.':'Aucune affectation pour le moment.'}</p>
    :<div aria-busy={list.loading} className={`grid gap-3 ${list.loading?'pointer-events-none opacity-60':''}`}>
      <p className="text-sm">{list.data.total} {list.data.total>1?'affectations':'affectation'}</p>
      <AssignmentRows items={list.data.items} showHospital actions={actions}/>
      <Pager page={filter.page} total={list.data.total} perPage={PER_PAGE} busy={list.loading} onPage={page=>change({page})}/>
    </div>}
    {dialog?.type==='create'&&<AssignmentForm teacherId={teacherId} onClose={()=>setDialog(undefined)} onSaved={saved}/>}
    {dialog?.type==='edit'&&<AssignmentForm assignment={dialog.item} onClose={()=>setDialog(undefined)} onSaved={saved}/>}
    {dialog?.type==='remove'&&<RemoveDialog item={dialog.item} onClose={()=>setDialog(undefined)} onDone={saved}/>}
  </div>);
}

function RemoveDialog({item,onClose,onDone}:{item:Assignment;onClose:()=>void;onDone:(message:string)=>void}){
  const [busy,setBusy]=useState(false);
  const [failure,setFailure]=useState('');
  async function confirm(){
    setBusy(true);setFailure('');
    try{await removeAssignment(item.id);onDone('L’affectation a été retirée.')}
    catch(error){setFailure(assignmentError(error));setBusy(false)}
  }
  return(<Modal title="Retirer l’affectation ?" onClose={onClose} busy={busy}>
    <p className="mt-4 break-words">{item.teacher.full_name} — {item.subject.name}, {levelCode(item.school_cycle,item.school_grade)}. Les groupes ne sont pas modifiés.</p>
    {failure&&<p role="alert" className="mt-3 !text-red-700">{failure}</p>}
    <div className="mt-6 flex flex-col-reverse gap-3 sm:flex-row sm:justify-end">
      <button type="button" className={secondaryButton} disabled={busy} onClick={onClose}>Annuler</button>
      <button type="button" className="btn justify-center disabled:opacity-60" disabled={busy} onClick={confirm}>Retirer</button>
    </div>
  </Modal>);
}
