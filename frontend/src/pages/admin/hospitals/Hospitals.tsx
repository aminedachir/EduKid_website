import {useCallback,useEffect,useState} from 'react';
import {CheckCircle2,Eye,Pencil,Plus,Power,RefreshCw,Search,X} from 'lucide-react';
import {Hospital,HospitalList,listHospitals,PER_PAGE,StatusFilter} from '../../../api/hospitals';
import {secondaryButton} from '../../../components/admin/Modal';
import {formatNumber} from '../../../components/admin/BarList';
import Mascot from '../../../components/Mascot';
import HospitalDetails from './HospitalDetails';
import HospitalForm from './HospitalForm';
import StatusBadge from './StatusBadge';
import StatusDialog from './StatusDialog';
import {formatDate} from './format';

const panel='rounded-3xl border border-navy/10 bg-white';
const FILTERS:[StatusFilter,string][]=[['all','Tous'],['active','Actifs'],['inactive','Inactifs']];
type Dialog={type:'create'}|{type:'details';id:number}|{type:'edit';hospital:Hospital}|{type:'status';hospital:Hospital};

export default function Hospitals(){
  const [search,setSearch]=useState('');
  const [query,setQuery]=useState({q:'',status:'all' as StatusFilter,page:1});
  const [data,setData]=useState<HospitalList>();
  const [loading,setLoading]=useState(true);
  const [failed,setFailed]=useState(false);
  const [version,setVersion]=useState(0);
  const [dialog,setDialog]=useState<Dialog>();
  const [notice,setNotice]=useState('');
  const reload=useCallback(()=>setVersion(n=>n+1),[]);
  const close=()=>setDialog(undefined);

  useEffect(()=>{ // wait for a pause in typing before searching
    const timer=setTimeout(()=>setQuery(current=>current.q===search.trim()?current:{...current,q:search.trim(),page:1}),300);
    return()=>clearTimeout(timer);
  },[search]);

  useEffect(()=>{
    const controller=new AbortController();
    setLoading(true);setFailed(false);
    listHospitals(query.q,query.status,query.page,controller.signal)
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
  const reset=()=>{setSearch('');setQuery({q:'',status:'all',page:1})};
  const filtered=query.q!==''||query.status!=='all';
  const pages=data?Math.max(1,Math.ceil(data.total/PER_PAGE)):1;
  const count=(hospital:Hospital)=>data?.children[hospital.id]??0;

  const actions=(hospital:Hospital)=>{
    const active=hospital.user.is_active;
    const items=[['Voir',Eye,()=>setDialog({type:'details',id:hospital.id})],['Modifier',Pencil,()=>setDialog({type:'edit',hospital})],
      [active?'Désactiver':'Activer',Power,()=>setDialog({type:'status',hospital})]] as const;
    return(<div className="flex gap-1">{items.map(([label,Icon,run])=><button key={label} type="button" title={label}
      aria-label={`${label} : ${hospital.institution_name}`} onClick={run}
      className="grid h-11 w-11 place-items-center rounded-full text-navy transition-colors hover:bg-navy-soft"><Icon aria-hidden size={18}/></button>)}</div>);
  };

  return(<div className="grid gap-5">
    <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
      <p>Gérez les comptes des hôpitaux partenaires.</p>
      <button type="button" className="btn shrink-0 justify-center gap-2" onClick={()=>{setNotice('');setDialog({type:'create'})}}><Plus aria-hidden size={18}/>Ajouter un hôpital</button>
    </div>

    <div role="status">{notice&&<div className="flex items-center gap-3 rounded-2xl border border-leaf/30 bg-leaf-soft px-4 py-3 text-leaf-dark">
      <CheckCircle2 aria-hidden className="shrink-0"/><p className="min-w-0 flex-1 break-words !text-leaf-dark">{notice}</p>
      <button type="button" aria-label="Fermer le message" onClick={()=>setNotice('')} className="rounded-full p-1"><X aria-hidden size={18}/></button></div>}</div>

    <div className={`${panel} flex flex-col gap-3 p-4 md:flex-row md:items-center`}>
      <label className="relative min-w-0 flex-1"><span className="sr-only">Rechercher par nom d’établissement</span>
        <Search aria-hidden size={18} className="pointer-events-none absolute left-4 top-1/2 -translate-y-1/2 text-slate-400"/>
        <input type="search" maxLength={200} value={search} onChange={e=>setSearch(e.target.value)} placeholder="Rechercher un hôpital"
          className="min-h-[2.75rem] w-full rounded-full border border-navy/20 bg-white pl-11 pr-4"/></label>
      <div role="group" aria-label="Filtrer par état du compte" className="flex rounded-full bg-navy-soft p-1">{FILTERS.map(([value,label])=>
        <button key={value} type="button" aria-pressed={query.status===value} onClick={()=>setQuery({q:search.trim(),status:value,page:1})}
          className={`min-h-[2.5rem] flex-1 rounded-full px-4 font-semibold transition-colors ${query.status===value?'bg-white text-navy-dark shadow-sm':'text-navy'}`}>{label}</button>)}</div>
    </div>

    {failed?<div className={`${panel} p-8 text-center`}><p role="alert">Impossible de charger les hôpitaux.</p>
      <button type="button" className="btn mt-5 gap-2" onClick={reload}><RefreshCw aria-hidden size={18}/>Réessayer</button></div>
    :!data?<div role="status" className="grid gap-3"><span className="sr-only">Chargement des hôpitaux…</span>
      {[1,2,3].map(n=><div key={n} aria-hidden className="h-20 animate-pulse rounded-3xl bg-white motion-reduce:animate-none"/>)}</div>
    :<div aria-busy={loading} className={`grid gap-4 transition-opacity ${loading?'pointer-events-none opacity-60':''}`}>
      {data.total===0?<div className={`${panel} dots px-6 py-12 text-center`}>
        <Mascot mood="think" className="mx-auto w-24"/>
        <h2 className="mt-4 !text-2xl">{filtered?'Aucun résultat':'Aucun hôpital pour le moment'}</h2>
        <p className="mx-auto mt-2 max-w-md">{filtered?'Aucun hôpital ne correspond à cette recherche ou à ce filtre.':'Ajoutez le premier hôpital partenaire avec le bouton « Ajouter un hôpital ».'}</p>
        {filtered&&<button type="button" className={`${secondaryButton} mt-6`} onClick={reset}>Effacer les filtres</button>}
      </div>:<>
        <p className="text-sm text-slate-500">{formatNumber(data.total)} {data.total>1?'hôpitaux':'hôpital'}</p>

        <div className={`${panel} hidden overflow-x-auto xl:block`}>
          <table className="w-full text-left">
            <caption className="sr-only">Liste des hôpitaux</caption>
            <thead className="border-b border-navy/10 text-sm text-slate-500"><tr>
              {['Hôpital','Contact','Enfants','État','Créé le','Actions'].map(title=><th key={title} scope="col" className="px-4 py-3 font-semibold">{title}</th>)}</tr></thead>
            <tbody className="divide-y divide-navy/10">{data.items.map(hospital=><tr key={hospital.id} className="transition-colors hover:bg-navy-soft/40">
              <th scope="row" className="max-w-[16rem] break-words px-4 py-3 font-semibold text-navy-dark">{hospital.institution_name}
                {hospital.address&&<span className="block text-sm font-normal text-slate-500">{hospital.address}</span>}</th>
              <td className="max-w-[16rem] break-all px-4 py-3">{hospital.user.email}
                {hospital.phone&&<span className="block break-words text-sm text-slate-500">{hospital.phone}</span>}</td>
              <td className="px-4 py-3 font-semibold text-navy-dark">{formatNumber(count(hospital))}</td>
              <td className="px-4 py-3"><StatusBadge active={hospital.user.is_active}/></td>
              <td className="px-4 py-3">{formatDate(hospital.user.created_at)}</td>
              <td className="px-2 py-3">{actions(hospital)}</td></tr>)}</tbody>
          </table>
        </div>

        <ul className="grid gap-4 md:grid-cols-2 xl:hidden">{data.items.map(hospital=><li key={hospital.id} className={`${panel} flex min-w-0 flex-col p-5`}>
          <div className="flex flex-wrap items-start justify-between gap-2">
            <h2 className="min-w-0 flex-1 break-words !text-lg">{hospital.institution_name}</h2><StatusBadge active={hospital.user.is_active}/></div>
          <dl className="mt-3 grid gap-1 text-sm">{([['E-mail',hospital.user.email],['Téléphone',hospital.phone],['Adresse',hospital.address],
            ['Enfants',formatNumber(count(hospital))],['Créé le',formatDate(hospital.user.created_at)]] as const).filter(([,value])=>value).map(([term,value])=>
            <div key={term} className="flex gap-2"><dt className="shrink-0 text-slate-500">{term}</dt><dd className="min-w-0 flex-1 break-words text-right font-semibold text-navy-dark [overflow-wrap:anywhere]">{value}</dd></div>)}</dl>
          <div className="mt-auto flex justify-end pt-3">{actions(hospital)}</div>
        </li>)}</ul>

        {pages>1&&<nav aria-label="Pagination" className="flex items-center justify-center gap-3">
          <button type="button" className={secondaryButton} disabled={query.page<=1||loading} onClick={()=>setQuery({...query,page:query.page-1})}>Précédent</button>
          <span className="text-sm">Page {query.page} sur {pages}</span>
          <button type="button" className={secondaryButton} disabled={query.page>=pages||loading} onClick={()=>setQuery({...query,page:query.page+1})}>Suivant</button></nav>}
      </>}
    </div>}

    {dialog?.type==='create'&&<HospitalForm onClose={close} onSaved={h=>saved(`Le compte de « ${h.institution_name} » a été créé.`)}/>}
    {dialog?.type==='edit'&&<HospitalForm hospital={dialog.hospital} onClose={close} onSaved={h=>saved(`« ${h.institution_name} » a été mis à jour.`)}/>}
    {dialog?.type==='details'&&<HospitalDetails id={dialog.id} childCount={data?.children[dialog.id]??0} onClose={close}
      onEdit={hospital=>setDialog({type:'edit',hospital})} onStatus={hospital=>setDialog({type:'status',hospital})}/>}
    {dialog?.type==='status'&&<StatusDialog hospital={dialog.hospital} onClose={close}
      onDone={h=>saved(`Le compte de « ${h.institution_name} » est ${h.user.is_active?'activé':'désactivé'}.`)}/>}
  </div>);
}
