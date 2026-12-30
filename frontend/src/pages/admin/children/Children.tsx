import {useCallback,useEffect,useState} from 'react';
import {CheckCircle2,Eye,Power,RefreshCw,Search,X} from 'lucide-react';
import {Child,ChildList,ChildQuery,LEVELS,levelCode,levelLabel,listChildren,PER_PAGE} from '../../../api/children';
import {fetchStatistics,Statistics} from '../../../api/admin';
import type {StatusFilter} from '../../../api/hospitals';
import {secondaryButton} from '../../../components/admin/Modal';
import {formatNumber} from '../../../components/admin/BarList';
import Mascot from '../../../components/Mascot';
import StatusBadge from '../hospitals/StatusBadge';
import ChildDetails from './ChildDetails';
import StatusDialog from './StatusDialog';
import {formatDate} from '../hospitals/format';

const panel='rounded-3xl border border-navy/10 bg-white';
const FILTERS:[StatusFilter,string][]=[['all','Tous'],['active','Actifs'],['inactive','Inactifs']];
type Dialog={type:'details';id:number}|{type:'status';child:Child};
const ALL:ChildQuery={q:'',status:'all',hospital:'',level:'',page:1};
const select='min-h-[2.75rem] w-full min-w-0 rounded-full border border-navy/20 bg-white px-4';

export default function Children(){
  const [search,setSearch]=useState('');
  const [query,setQuery]=useState(ALL);
  const [data,setData]=useState<ChildList>();
  const [hospitals,setHospitals]=useState<Statistics['children_by_hospital']>();
  const [hospitalsFailed,setHospitalsFailed]=useState(false);
  const [loading,setLoading]=useState(true);
  const [failed,setFailed]=useState(false);
  const [version,setVersion]=useState(0);
  const [dialog,setDialog]=useState<Dialog>();
  const [notice,setNotice]=useState('');
  const reload=useCallback(()=>setVersion(n=>n+1),[]);
  const close=()=>setDialog(undefined);

  useEffect(()=>{ // every hospital, for the filter; reloaded with the list
    const controller=new AbortController();
    setHospitalsFailed(false);
    fetchStatistics(controller.signal)
      .then(result=>{if(!controller.signal.aborted)setHospitals([...result.children_by_hospital].sort((a,b)=>a.institution_name.localeCompare(b.institution_name,'fr')))})
      .catch(()=>{if(!controller.signal.aborted)setHospitalsFailed(true)});
    return()=>controller.abort();
  },[version]);

  useEffect(()=>{ // wait for a pause in typing before searching
    const timer=setTimeout(()=>setQuery(current=>current.q===search.trim()?current:{...current,q:search.trim(),page:1}),300);
    return()=>clearTimeout(timer);
  },[search]);

  useEffect(()=>{
    const controller=new AbortController();
    setLoading(true);setFailed(false);
    listChildren(query,controller.signal)
      .then(result=>{
        if(controller.signal.aborted)return;
        // The last row of a page may have left the current filter.
        if(!result.items.length&&result.page>1){setQuery(current=>({...current,page:current.page-1}));return}
        setData(result);setLoading(false);
      })
      .catch(()=>{if(!controller.signal.aborted){setFailed(true);setLoading(false)}});
    return()=>controller.abort();
  },[query,version]);

  function saved(message:string){close();setNotice(message);reload()}
  const reset=()=>{setSearch('');setQuery(ALL)};
  const filtered=query.q!==''||query.status!=='all'||query.hospital!==''||query.level!=='';
  const pages=data?Math.max(1,Math.ceil(data.total/PER_PAGE)):1;

  const actions=(child:Child)=>{
    const items=[['Voir',Eye,()=>setDialog({type:'details',id:child.id})],
      [child.user.is_active?'Désactiver':'Activer',Power,()=>setDialog({type:'status',child})]] as const;
    return(<div className="flex gap-1">{items.map(([label,Icon,run])=><button key={label} type="button" title={label}
      aria-label={`${label} : ${child.user.full_name}`} onClick={run}
      className="grid h-11 w-11 place-items-center rounded-full text-navy transition-colors hover:bg-navy-soft"><Icon aria-hidden size={18}/></button>)}</div>);
  };

  return(<div className="grid gap-5">
    <p>Suivez les comptes des élèves de tous les hôpitaux. Les enfants sont inscrits par leur hôpital.</p>

    <div role="status">{notice&&<div className="flex items-center gap-3 rounded-2xl border border-leaf/30 bg-leaf-soft px-4 py-3 text-leaf-dark">
      <CheckCircle2 aria-hidden className="shrink-0"/><p className="min-w-0 flex-1 break-words !text-leaf-dark">{notice}</p>
      <button type="button" aria-label="Fermer le message" onClick={()=>setNotice('')} className="rounded-full p-1"><X aria-hidden size={18}/></button></div>}</div>

    <div className={`${panel} grid gap-3 p-4`}>
      <div className="flex flex-col gap-3 md:flex-row md:items-center">
      <label className="relative min-w-0 flex-1"><span className="sr-only">Rechercher par nom ou nom d’utilisateur</span>
        <Search aria-hidden size={18} className="pointer-events-none absolute left-4 top-1/2 -translate-y-1/2 text-slate-400"/>
        <input type="search" maxLength={200} value={search} onChange={e=>setSearch(e.target.value)} placeholder="Nom ou identifiant"
          className="min-h-[2.75rem] w-full rounded-full border border-navy/20 bg-white pl-11 pr-4"/></label>
      <div role="group" aria-label="Filtrer par état du compte" className="flex rounded-full bg-navy-soft p-1">{FILTERS.map(([value,label])=>
        <button key={value} type="button" aria-pressed={query.status===value} onClick={()=>setQuery({...query,q:search.trim(),status:value,page:1})}
          className={`min-h-[2.5rem] flex-1 rounded-full px-4 font-semibold transition-colors ${query.status===value?'bg-white text-navy-dark shadow-sm':'text-navy'}`}>{label}</button>)}</div>
      </div>
      <div className="grid gap-3 sm:grid-cols-2">
        <select aria-label="Filtrer par hôpital" className={select} value={query.hospital} disabled={!hospitals}
          onChange={e=>setQuery({...query,q:search.trim(),hospital:e.target.value,page:1})}>
          <option value="">Tous les hôpitaux</option>
          {hospitals?.map(h=><option key={h.hospital_id} value={h.hospital_id}>{h.institution_name}</option>)}</select>
        <select aria-label="Filtrer par année scolaire" className={select} value={query.level}
          onChange={e=>setQuery({...query,q:search.trim(),level:e.target.value,page:1})}>
          <option value="">Toutes les années</option>
          {LEVELS.map(({code,cycle,grade})=><option key={code} value={code}>{levelLabel(cycle,grade)}</option>)}</select>
      </div>
      {hospitalsFailed&&<p role="alert" className="text-sm text-red-700">La liste des hôpitaux n’a pas pu être chargée. <button type="button" className="font-semibold underline" onClick={reload}>Réessayer</button></p>}
    </div>

    {failed?<div className={`${panel} p-8 text-center`}><p role="alert">Impossible de charger les enfants.</p>
      <button type="button" className="btn mt-5 gap-2" onClick={reload}><RefreshCw aria-hidden size={18}/>Réessayer</button></div>
    :!data?<div role="status" className="grid gap-3"><span className="sr-only">Chargement des enfants…</span>
      {[1,2,3].map(n=><div key={n} aria-hidden className="h-20 animate-pulse rounded-3xl bg-white motion-reduce:animate-none"/>)}</div>
    :<div aria-busy={loading} className={`grid gap-4 transition-opacity ${loading?'pointer-events-none opacity-60':''}`}>
      {data.total===0?<div className={`${panel} dots px-6 py-12 text-center`}>
        <Mascot mood="think" className="mx-auto w-24"/>
        <h2 className="mt-4 !text-2xl">{filtered?'Aucun résultat':'Aucun enfant pour le moment'}</h2>
        <p className="mx-auto mt-2 max-w-md">{filtered?'Aucun enfant ne correspond à cette recherche ou à ces filtres.':'Les comptes apparaîtront ici dès qu’un hôpital aura inscrit un enfant.'}</p>
        {filtered&&<button type="button" className={`${secondaryButton} mt-6`} onClick={reset}>Effacer les filtres</button>}
      </div>:<>
        <p className="text-sm text-slate-500">{formatNumber(data.total)} {data.total>1?'enfants':'enfant'}</p>

        <div className={`${panel} hidden overflow-x-auto xl:block`}>
          <table className="w-full text-left">
            <caption className="sr-only">Liste des enfants</caption>
            <thead className="border-b border-navy/10 text-sm text-slate-500"><tr>
              {['Enfant','Nom d’utilisateur','Année','Hôpital','État','Inscrit le','Actions'].map(title=><th key={title} scope="col" className="px-4 py-3 font-semibold">{title}</th>)}</tr></thead>
            <tbody className="divide-y divide-navy/10">{data.items.map(child=><tr key={child.id} className="transition-colors hover:bg-navy-soft/40">
              <th scope="row" className="max-w-[12rem] break-words px-3 py-3 font-semibold text-navy-dark">{child.user.full_name}</th>
              <td className="max-w-[10rem] break-all px-3 py-3">{child.user.username}</td>
              <td className="whitespace-nowrap px-3 py-3">{levelCode(child.school_cycle,child.school_grade)}</td>
              <td className="max-w-[12rem] break-words px-3 py-3">{child.hospital.institution_name}</td>
              <td className="px-3 py-3"><StatusBadge active={child.user.is_active}/></td>
              <td className="px-3 py-3">{formatDate(child.user.created_at)}</td>
              <td className="px-2 py-3">{actions(child)}</td></tr>)}</tbody>
          </table>
        </div>

        <ul className="grid gap-4 md:grid-cols-2 xl:hidden">{data.items.map(child=><li key={child.id} className={`${panel} flex min-w-0 flex-col p-5`}>
          <div className="flex flex-wrap items-start justify-between gap-2">
            <h2 className="min-w-0 flex-1 break-words !text-lg">{child.user.full_name}</h2><StatusBadge active={child.user.is_active}/></div>
          <dl className="mt-3 grid gap-1 text-sm">{[['Utilisateur',child.user.username],['Année',levelLabel(child.school_cycle,child.school_grade)],
            ['Hôpital',child.hospital.institution_name],['Inscrit le',formatDate(child.user.created_at)]].map(([term,value])=>
            <div key={term} className="flex gap-2"><dt className="shrink-0 text-slate-500">{term}</dt><dd className="min-w-0 flex-1 break-words text-right font-semibold text-navy-dark [overflow-wrap:anywhere]">{value}</dd></div>)}</dl>
          <div className="mt-auto flex justify-end pt-3">{actions(child)}</div>
        </li>)}</ul>

        {pages>1&&<nav aria-label="Pagination" className="flex items-center justify-center gap-3">
          <button type="button" className={secondaryButton} disabled={query.page<=1||loading} onClick={()=>setQuery({...query,page:query.page-1})}>Précédent</button>
          <span className="text-sm">Page {query.page} sur {pages}</span>
          <button type="button" className={secondaryButton} disabled={query.page>=pages||loading} onClick={()=>setQuery({...query,page:query.page+1})}>Suivant</button></nav>}
      </>}
    </div>}

    {dialog?.type==='details'&&<ChildDetails id={dialog.id} onClose={close} onStatus={child=>setDialog({type:'status',child})}/>}
    {dialog?.type==='status'&&<StatusDialog child={dialog.child} onClose={close}
      onDone={c=>saved(`Le compte de « ${c.user.full_name} » est ${c.user.is_active?'activé':'désactivé'}.`)}/>}
  </div>);
}
