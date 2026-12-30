import {levelCode,levelLabel} from '../../api/children';
import {useCallback,useEffect,useState} from 'react';
import {Baby,GraduationCap,Hospital,LucideIcon,RefreshCw,Users} from 'lucide-react';
import {fetchStatistics,Statistics as Data} from '../../api/admin';
import Mascot from '../Mascot';
import BarList,{formatNumber} from './BarList';

const panel='rounded-3xl border border-navy/10 bg-white p-6';
const SHOWN=6; // hospitals listed before "show all"
const CARDS:[keyof Data['totals'],string,LucideIcon,string][]=[
  ['hospitals','Hôpitaux',Hospital,'bg-navy-soft text-navy'],
  ['children','Enfants',Baby,'bg-[#FFF0EC] text-[#A83C28]'],
  ['teachers','Enseignants',GraduationCap,'bg-[#FFF6DF] text-[#855A00]'],
  ['users','Utilisateurs',Users,'bg-leaf-soft text-leaf-dark']];

function useStatistics(){
  const [state,setState]=useState<{data?:Data;failed?:boolean}>({});
  const [attempt,setAttempt]=useState(0);
  useEffect(()=>{
    const controller=new AbortController();
    setState({});
    fetchStatistics(controller.signal)
      .then(data=>{if(!controller.signal.aborted)setState({data})})
      .catch(()=>{if(!controller.signal.aborted)setState({failed:true})});
    return()=>controller.abort();
  },[attempt]);
  return {...state,retry:useCallback(()=>setAttempt(n=>n+1),[])};
}

function Hospitals({rows}:{rows:Data['children_by_hospital']}){
  const [all,setAll]=useState(false);
  const bars=(all?rows:rows.slice(0,SHOWN)).map(row=>({key:row.hospital_id,label:row.institution_name,value:row.children}));
  return(<section aria-labelledby="by-hospital" className={panel}>
    <h2 id="by-hospital" className="!text-2xl">Enfants par hôpital</h2>
    {rows.length===0?<p className="mt-3">Aucun hôpital enregistré pour le moment.</p>:<>
      <BarList bars={bars} max={Math.max(...rows.map(row=>row.children))}/>
      {rows.length>SHOWN&&<button type="button" aria-expanded={all} onClick={()=>setAll(!all)} className="mt-5 font-semibold text-leaf-dark underline">
        {all?'Réduire la liste':`Afficher les ${formatNumber(rows.length)} hôpitaux`}</button>}</>}
  </section>);
}

export default function Statistics(){
  const {data,failed,retry}=useStatistics();

  if(failed)return(<section className={`${panel} text-center`}>
    <p role="alert">Impossible de charger les statistiques.</p>
    <button type="button" className="btn mt-5 gap-2" onClick={retry}><RefreshCw aria-hidden size={18}/>Réessayer</button>
  </section>);

  if(!data)return(<div role="status" className="grid grid-cols-2 gap-4 lg:grid-cols-4">
    <span className="sr-only">Chargement des statistiques…</span>
    {CARDS.map(([key])=><div key={key} aria-hidden className="h-36 animate-pulse rounded-3xl bg-white motion-reduce:animate-none"/>)}
  </div>);

  const {totals,accounts,children_by_hospital,children_by_grade}=data;
  // The signed-in admin always exists, so "no data" means no hospital, teacher or child yet.
  const empty=!totals.hospitals&&!totals.teachers&&!totals.children;
  const states:[string,number,string][]=[['Comptes actifs',accounts.active,'bg-leaf'],['Comptes désactivés',accounts.inactive,'bg-slate-400']];

  return(<div className="grid gap-5">
    <section aria-labelledby="figures">
      <h2 id="figures" className="!text-2xl">Statistiques</h2>
      <ul className="mt-3 grid grid-cols-2 gap-4 lg:grid-cols-4">{CARDS.map(([key,label,Icon,tone])=>
        <li key={key} className="min-w-0 rounded-3xl border border-navy/10 bg-white p-4 sm:p-6">
          <span className={`grid h-11 w-11 place-items-center rounded-2xl ${tone}`}><Icon aria-hidden/></span>
          <p className="mt-3 flex flex-col-reverse"><span className="break-words text-sm sm:text-base">{label}</span>
            <span className="font-display text-4xl font-extrabold text-navy-dark">{formatNumber(totals[key])}</span></p>
        </li>)}</ul>
    </section>

    <section aria-labelledby="accounts" className={panel}>
      <h2 id="accounts" className="!text-2xl">État des comptes</h2>
      <div aria-hidden className="mt-4 flex h-3 overflow-hidden rounded-full bg-navy-soft">{states.map(([label,value,color])=>
        <div key={label} className={color} style={{width:`${totals.users?value/totals.users*100:0}%`}}/>)}</div>
      <dl className="mt-3 flex flex-wrap gap-x-8 gap-y-2">{states.map(([label,value,color])=><div key={label} className="flex items-center gap-2">
        <span aria-hidden className={`h-3 w-3 rounded-full ${color}`}/><dt>{label}</dt><dd className="font-semibold text-navy-dark">{formatNumber(value)}</dd></div>)}</dl>
      <p className="mt-2 text-sm text-slate-500">Les totaux incluent les comptes désactivés.</p>
    </section>

    {empty?<section className="dots rounded-3xl border border-navy/10 bg-white px-6 py-10 text-center">
      <Mascot mood="think" className="mx-auto w-24"/>
      <h2 className="mt-4 !text-2xl">Aucune donnée pour le moment</h2>
      <p className="mx-auto mt-2 max-w-md">Les répartitions s’afficheront après l’enregistrement des hôpitaux, des enseignants et des enfants.</p>
    </section>:<div className="grid items-start gap-5 xl:grid-cols-2">
      <Hospitals rows={children_by_hospital}/>
      <section aria-labelledby="by-grade" className={panel}>
        <h2 id="by-grade" className="!text-2xl">Enfants par année scolaire</h2>
        {totals.children===0?<p className="mt-3">Aucun enfant inscrit pour le moment.</p>:
          <BarList color="bg-leaf" max={Math.max(...children_by_grade.map(row=>row.children))}
            bars={children_by_grade.map(row=>({key:levelCode(row.school_cycle,row.grade),label:levelLabel(row.school_cycle,row.grade),value:row.children}))}/>}
      </section>
    </div>}
  </div>);
}
