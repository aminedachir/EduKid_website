import {useEffect,useState} from 'react';
import {Search} from 'lucide-react';
import {assignChild,Group} from '../../../api/groups';
import {listOwnChildren,OwnChild} from '../../../api/hospital';
import {levelCode} from '../../../api/children';
import Modal,{secondaryButton} from '../../../components/admin/Modal';
import StatusBadge from '../../admin/hospitals/StatusBadge';
import {groupError,useLoad} from './shared';

/** The unassigned children of the group's level; stays open to add several. */
export default function AddChildDialog({group,onClose,onAdded}:{group:Group;onClose:()=>void;onAdded:(child:OwnChild)=>void}){
  const level=levelCode(group.school_cycle,group.school_grade);
  const [search,setSearch]=useState('');
  const [q,setQ]=useState('');
  const [page,setPage]=useState(1);
  const [busy,setBusy]=useState(false);
  const [failure,setFailure]=useState('');
  useEffect(()=>{
    if(search.trim()===q)return;
    const timer=setTimeout(()=>{setQ(search.trim());setPage(1)},300);
    return()=>clearTimeout(timer);
  },[search,q]);
  const list=useLoad(signal=>listOwnChildren({q,status:'all',level,group:'none',page},signal),`${q}|${page}`);
  const pages=list.data?Math.max(1,Math.ceil(list.data.total/list.data.per_page)):1;
  useEffect(()=>{if(list.data&&!list.data.items.length&&page>1)setPage(pages)},[list.data]);

  async function add(child:OwnChild){
    setBusy(true);setFailure('');
    try{onAdded(await assignChild(child.id,group.id))}
    catch(error){setFailure(groupError(error))}
    setBusy(false);list.reload();
  }

  return(<Modal title="Ajouter des enfants" onClose={onClose} busy={busy}>
    <p className="mt-3 text-sm">Enfants {level} qui ne sont dans aucun groupe.</p>
    <label className="relative mt-3 block"><span className="sr-only">Rechercher un enfant à ajouter</span>
      <Search aria-hidden size={18} className="pointer-events-none absolute left-4 top-1/2 -translate-y-1/2 text-slate-400"/>
      <input type="search" maxLength={200} value={search} onChange={e=>setSearch(e.target.value)} placeholder="Nom ou identifiant"
        className="min-h-[2.75rem] w-full rounded-full border border-navy/20 bg-white pl-11 pr-4"/></label>
    {failure&&<p role="alert" className="mt-3 text-red-700">{failure}</p>}
    {list.failure?<p role="alert" className="mt-4">Impossible de charger les enfants.{' '}
        <button type="button" className="font-semibold text-navy underline" onClick={list.reload}>Réessayer</button></p>
    :!list.data?<p role="status" className="mt-4 animate-pulse">Chargement…</p>
    :list.data.total===0?<p className="mt-4">{q?'Aucun enfant ne correspond à cette recherche.':'Aucun enfant non affecté à ce niveau.'}</p>
    :<ul aria-label="Enfants à ajouter" className="mt-3 divide-y divide-navy/10">{list.data.items.map(child=><li key={child.id} className="flex flex-wrap items-center gap-3 py-3">
      <span className="min-w-0 flex-1 break-words font-semibold text-navy-dark">{child.user.full_name}</span>
      <StatusBadge active={child.user.is_active}/>
      <button type="button" className={secondaryButton} disabled={busy||list.loading} aria-label={`Ajouter : ${child.user.full_name}`} onClick={()=>add(child)}>Ajouter</button></li>)}</ul>}
    {pages>1&&<nav aria-label="Pagination des enfants à ajouter" className="mt-3 flex items-center justify-center gap-3">
      <button type="button" className={secondaryButton} disabled={page<=1||list.loading} onClick={()=>setPage(page-1)}>Précédent</button>
      <span className="text-sm">Page {page} sur {pages}</span>
      <button type="button" className={secondaryButton} disabled={page>=pages||list.loading} onClick={()=>setPage(page+1)}>Suivant</button></nav>}
    <div className="mt-6 flex justify-end"><button type="button" className="btn" disabled={busy} onClick={onClose}>Terminer</button></div>
  </Modal>);
}
