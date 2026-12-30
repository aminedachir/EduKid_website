import {useCallback,useEffect,useRef,useState} from 'react';
import {Link,useSearchParams} from 'react-router-dom';
import {Eye,Power,RefreshCw,Search,UserPlus} from 'lucide-react';
import {listOwnChildren,OwnChild,OwnChildList,OwnChildQuery,PER_PAGE,setOwnChildStatus} from '../../../api/hospital';
import {LEVELS,levelLabel} from '../../../api/children';
import type {StatusFilter} from '../../../api/hospitals';
import {secondaryButton} from '../../../components/admin/Modal';
import {formatNumber} from '../../../components/admin/BarList';
import Mascot from '../../../components/Mascot';
import StatusBadge from '../../admin/hospitals/StatusBadge';
import {formatDate} from '../../admin/hospitals/format';
import StatusDialog from '../../admin/children/StatusDialog';
import Notice,{statusMessage} from './Notice';
import {listAllGroups} from '../../../api/groups';
import {Unassigned,useLoad} from '../groups/shared';

const panel='rounded-3xl border border-navy/10 bg-white';
const FILTERS:[StatusFilter,string][]=[['all','Tous'],['active','Actifs'],['inactive','Inactifs']];
const icon='grid h-11 w-11 place-items-center rounded-full text-navy transition-colors hover:bg-navy-soft';

// Filters live in the address, so they survive a reload and the way back from a child's page.
function readQuery(params:URLSearchParams):OwnChildQuery{
  const status=params.get('status'),level=params.get('level')??'',group=params.get('group')??'',page=Number(params.get('page'));
  return {q:(params.get('q')??'').slice(0,200).trim(),status:status==='active'||status==='inactive'?status:'all',
    level:LEVELS.some(item=>item.code===level)?level:'',
    group:group==='none'||/^[1-9][0-9]{0,8}$/.test(group)?group:'',page:Number.isInteger(page)&&page>0&&page<=1000000?page:1};
}

export default function Children(){
  const [params,setParams]=useSearchParams();
  const query=readQuery(params);
  const {q,status,level,group,page}=query;
  const groups=useLoad(signal=>listAllGroups('',signal),'groups');
  const [search,setSearch]=useState(q);
  const written=useRef(q);
  const [data,setData]=useState<OwnChildList>();
  const [loading,setLoading]=useState(true);
  const [failed,setFailed]=useState(false);
  const [version,setVersion]=useState(0);
  const [target,setTarget]=useState<OwnChild>();
  const [notice,setNotice]=useState('');
  const reload=useCallback(()=>setVersion(n=>n+1),[]);

  function update(patch:Partial<OwnChildQuery>){
    const next={...query,q:search.trim(),page:1,...patch};
    written.current=next.q;
    const entries=Object.entries(next).filter(([key,value])=>value!==''&&!(key==='status'&&value==='all')&&!(key==='page'&&value===1));
    setParams(entries.map(([key,value])=>[key,String(value)] as [string,string]),{replace:true});
  }
  // The address changed from outside (menu link): show its search text.
  useEffect(()=>{if(q!==written.current){written.current=q;setSearch(q)}},[q]);
  useEffect(()=>{ // wait for a pause in typing before searching
    if(search.trim()===q)return;
    const timer=setTimeout(()=>update({}),300);
    return()=>clearTimeout(timer);
  },[search,q,status,level,group,page]); // a new filter restarts the timer, so it never applies old ones

  useEffect(()=>{
    const controller=new AbortController();
    setLoading(true);setFailed(false);
    listOwnChildren({q,status,level,group,page},controller.signal)
      .then(result=>{
        if(controller.signal.aborted)return;
        // Past the last page (a row left the filter, or an old link): go to the last one.
        if(!result.items.length&&result.page>1){update({q,page:Math.max(1,Math.ceil(result.total/result.per_page))});return}
        setData(result);setLoading(false);
      })
      .catch(()=>{if(!controller.signal.aborted){setFailed(true);setLoading(false)}});
    return()=>controller.abort();
  },[q,status,level,group,page,version]);

  const reset=()=>{setSearch('');written.current='';setParams({},{replace:true})};
  const filtered=q!==''||status!=='all'||level!==''||group!=='';
  const pages=data?Math.max(1,Math.ceil(data.total/PER_PAGE)):1;

  const groupName=(child:OwnChild)=>child.group?child.group.name:<Unassigned/>;
  const actions=(child:OwnChild)=>{
    const label=child.user.is_active?'Désactiver':'Activer';
    return(<div className="flex gap-1">
      <Link to={String(child.id)} state={{search:params.toString()}} title="Voir" aria-label={`Voir : ${child.user.full_name}`} className={icon}><Eye aria-hidden size={18}/></Link>
      <button type="button" title={label} aria-label={`${label} : ${child.user.full_name}`} onClick={()=>setTarget(child)} className={icon}><Power aria-hidden size={18}/></button>
    </div>);
  };

  return(<div className="grid gap-5">
    <div className="flex flex-wrap items-center justify-between gap-3">
      <p>Les comptes des enfants inscrits par votre établissement.</p>
      <Link to="nouveau" state={{search:params.toString()}} className="btn gap-2"><UserPlus aria-hidden size={18}/>Inscrire un enfant</Link>
    </div>
    <Notice text={notice} onClose={()=>setNotice('')}/>

    <div className={`${panel} grid gap-3 p-4`}>
      <label className="relative min-w-0"><span className="sr-only">Rechercher par nom ou nom d’utilisateur</span>
        <Search aria-hidden size={18} className="pointer-events-none absolute left-4 top-1/2 -translate-y-1/2 text-slate-400"/>
        <input type="search" maxLength={200} value={search} onChange={e=>setSearch(e.target.value)} placeholder="Nom ou identifiant"
          className="min-h-[2.75rem] w-full rounded-full border border-navy/20 bg-white pl-11 pr-4"/></label>
      <div className="flex flex-col gap-3 sm:flex-row sm:flex-wrap sm:items-center">
        <div role="group" aria-label="Filtrer par état du compte" className="flex rounded-full bg-navy-soft p-1">{FILTERS.map(([value,label])=>
          <button key={value} type="button" aria-pressed={status===value} onClick={()=>update({status:value})}
            className={`min-h-[2.5rem] flex-1 rounded-full px-4 font-semibold transition-colors ${status===value?'bg-white text-navy-dark shadow-sm':'text-navy'}`}>{label}</button>)}</div>
        <select aria-label="Filtrer par année scolaire" value={level} onChange={e=>update({level:e.target.value})}
          className="min-h-[2.75rem] min-w-0 flex-1 rounded-full border border-navy/20 bg-white px-4">
          <option value="">Toutes les années</option>
          {LEVELS.map(({code,cycle,grade})=><option key={code} value={code}>{levelLabel(cycle,grade)}</option>)}</select>
        <select aria-label="Filtrer par groupe" value={group} onChange={e=>update({group:e.target.value})}
          className="min-h-[2.75rem] min-w-0 flex-1 rounded-full border border-navy/20 bg-white px-4">
          <option value="">Tous les groupes</option><option value="none">Non affecté</option>
          {groups.data?.map(item=><option key={item.id} value={item.id}>{item.name}</option>)}</select>
        {(filtered||search!=='')&&<button type="button" className={secondaryButton} onClick={reset}>Effacer les filtres</button>}
      </div>
    </div>

    {failed?<div className={`${panel} p-8 text-center`}><p role="alert">Impossible de charger les enfants.</p>
      <button type="button" className="btn mt-5 gap-2" onClick={reload}><RefreshCw aria-hidden size={18}/>Réessayer</button></div>
    :!data?<div role="status" className="grid gap-3"><span className="sr-only">Chargement des enfants…</span>
      {[1,2,3].map(n=><div key={n} aria-hidden className="h-20 animate-pulse rounded-3xl bg-white motion-reduce:animate-none"/>)}</div>
    :<div aria-busy={loading} className={`grid gap-4 transition-opacity ${loading?'pointer-events-none opacity-60':''}`}>
      {data.total===0?<div className={`${panel} dots px-6 py-12 text-center`}>
        <Mascot mood="think" className="mx-auto w-24"/>
        <h2 className="mt-4 !text-2xl">{filtered?'Aucun résultat':'Aucun enfant pour le moment'}</h2>
        <p className="mx-auto mt-2 max-w-md">{filtered?'Aucun enfant ne correspond à cette recherche ou à ces filtres.':'Inscrivez un premier enfant avec le bouton « Inscrire un enfant ».'}</p>
      </div>:<>
        <p className="text-sm text-slate-500">{formatNumber(data.total)} {data.total>1?'enfants':'enfant'}</p>

        <div className={`${panel} hidden overflow-x-auto xl:block`}>
          <table className="w-full text-left">
            <caption className="sr-only">Liste des enfants</caption>
            <thead className="border-b border-navy/10 text-sm text-slate-500"><tr>
              {['Enfant','Nom d’utilisateur','Année scolaire','Groupe','État','Inscrit le','Actions'].map(title=><th key={title} scope="col" className="px-4 py-3 font-semibold">{title}</th>)}</tr></thead>
            <tbody className="divide-y divide-navy/10">{data.items.map(child=><tr key={child.id} className="transition-colors hover:bg-navy-soft/40">
              <th scope="row" className="max-w-[14rem] break-words px-4 py-3 font-semibold text-navy-dark">{child.user.full_name}</th>
              <td className="max-w-[12rem] break-all px-4 py-3">{child.user.username}</td>
              <td className="px-4 py-3">{levelLabel(child.school_cycle,child.school_grade)}</td>
              <td className="max-w-[12rem] break-words px-4 py-3">{groupName(child)}</td>
              <td className="px-4 py-3"><StatusBadge active={child.user.is_active}/></td>
              <td className="px-4 py-3">{formatDate(child.user.created_at)}</td>
              <td className="px-2 py-3">{actions(child)}</td></tr>)}</tbody>
          </table>
        </div>

        <ul className="grid gap-4 md:grid-cols-2 xl:hidden">{data.items.map(child=><li key={child.id} className={`${panel} flex min-w-0 flex-col p-5`}>
          <div className="flex flex-wrap items-start justify-between gap-2">
            <h2 className="min-w-0 flex-1 break-words !text-lg">{child.user.full_name}</h2><StatusBadge active={child.user.is_active}/></div>
          <dl className="mt-3 grid gap-1 text-sm">{[['Utilisateur',child.user.username],['Année',levelLabel(child.school_cycle,child.school_grade)],['Groupe',groupName(child)],['Inscrit le',formatDate(child.user.created_at)]].map(([term,value])=>
            <div key={term as string} className="flex gap-2"><dt className="shrink-0 text-slate-500">{term}</dt><dd className="min-w-0 flex-1 text-right font-semibold text-navy-dark [overflow-wrap:anywhere]">{value}</dd></div>)}</dl>
          <div className="mt-auto flex justify-end pt-3">{actions(child)}</div>
        </li>)}</ul>

        {pages>1&&<nav aria-label="Pagination" className="flex items-center justify-center gap-3">
          <button type="button" className={secondaryButton} disabled={page<=1||loading} onClick={()=>update({page:page-1})}>Précédent</button>
          <span className="text-sm">Page {page} sur {pages}</span>
          <button type="button" className={secondaryButton} disabled={page>=pages||loading} onClick={()=>update({page:page+1})}>Suivant</button></nav>}
      </>}
    </div>}

    {target&&<StatusDialog child={target} save={setOwnChildStatus} onClose={()=>setTarget(undefined)}
      onDone={saved=>{setTarget(undefined);setNotice(statusMessage(saved.user.full_name,saved.user.is_active));reload()}}/>}
  </div>);
}
