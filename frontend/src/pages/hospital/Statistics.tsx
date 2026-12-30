import {useCallback,useEffect,useState} from 'react';
import {Link} from 'react-router-dom';
import {Baby,RefreshCw,UserCheck,UserX} from 'lucide-react';
import {getHospitalStatistics,HospitalStatistics} from '../../api/hospital';
import {levelCode,levelLabel} from '../../api/children';
import BarList,{formatNumber} from '../../components/admin/BarList';
import Mascot from '../../components/Mascot';
import {hospitalPath} from '../../components/hospital/nav';

const panel='rounded-3xl border border-navy/10 bg-white p-6';
const CARDS=[['Total des enfants',Baby,'bg-navy-soft text-navy'],['Comptes actifs',UserCheck,'bg-leaf-soft text-leaf-dark'],
  ['Comptes désactivés',UserX,'bg-[#FFF6DF] text-[#855A00]']] as const;

export default function Statistics(){
  const [state,setState]=useState<{data?:HospitalStatistics;failed?:boolean}>({});
  const [attempt,setAttempt]=useState(0);
  const retry=useCallback(()=>setAttempt(n=>n+1),[]);
  useEffect(()=>{
    const controller=new AbortController();
    setState({});
    getHospitalStatistics(controller.signal)
      .then(data=>{if(!controller.signal.aborted)setState({data})})
      .catch(()=>{if(!controller.signal.aborted)setState({failed:true})});
    return()=>controller.abort();
  },[attempt]);
  const {data,failed}=state;

  if(failed)return(<section className={`${panel} text-center`}>
    <p role="alert">Impossible de charger les statistiques.</p>
    <button type="button" className="btn mt-5 gap-2" onClick={retry}><RefreshCw aria-hidden size={18}/>Réessayer</button>
  </section>);

  if(!data)return(<div role="status" className="grid gap-4 sm:grid-cols-3">
    <span className="sr-only">Chargement des statistiques…</span>
    {CARDS.map(([label])=><div key={label} aria-hidden className="h-36 animate-pulse rounded-3xl bg-white motion-reduce:animate-none"/>)}
  </div>);

  const {total_children:total,accounts,children_by_grade:grades}=data;
  const values=[total,accounts.active,accounts.inactive];
  const states=[['Actifs',accounts.active,'bg-leaf'],['Désactivés',accounts.inactive,'bg-slate-400']] as const;

  return(<div className="grid gap-5">
    <section aria-labelledby="figures">
      <h2 id="figures" className="!text-2xl">Statistiques</h2>
      <ul className="mt-3 grid gap-4 sm:grid-cols-3">{CARDS.map(([label,Icon,tone],index)=>
        <li key={label} className="min-w-0 rounded-3xl border border-navy/10 bg-white p-5">
          <span className={`grid h-11 w-11 place-items-center rounded-2xl ${tone}`}><Icon aria-hidden/></span>
          <p className="mt-3 flex flex-col-reverse"><span className="break-words">{label}</span>
            <span className="font-display text-4xl font-extrabold text-navy-dark">{formatNumber(values[index])}</span></p>
        </li>)}</ul>
    </section>

    {total===0?<section aria-labelledby="empty" className="dots rounded-3xl border border-navy/10 bg-white px-6 py-10 text-center">
      <Mascot mood="think" className="mx-auto w-24"/>
      <h2 id="empty" className="mt-4 !text-2xl">Aucun enfant inscrit pour le moment</h2>
      <p className="mx-auto mt-2 max-w-md">Inscrivez les enfants depuis la section Enfants. Les répartitions s’afficheront ensuite ici.</p>
      <Link to={hospitalPath('enfants')} className="btn mt-6">Voir la section Enfants</Link>
    </section>:<div className="grid items-start gap-5 xl:grid-cols-2">
      <section aria-labelledby="by-grade" className={panel}>
        <h2 id="by-grade" className="!text-2xl">Enfants par année scolaire</h2>
        <BarList color="bg-leaf" max={Math.max(...grades.map(row=>row.children))}
          bars={grades.map(row=>({key:levelCode(row.school_cycle,row.grade),label:levelLabel(row.school_cycle,row.grade),value:row.children}))}/>
      </section>
      <section aria-labelledby="accounts" className={panel}>
        <h2 id="accounts" className="!text-2xl">État des comptes</h2>
        <div aria-hidden className="mt-4 flex h-3 overflow-hidden rounded-full bg-navy-soft">{states.map(([label,value,color])=>
          <div key={label} className={color} style={{width:`${value/total*100}%`}}/>)}</div>
        <dl className="mt-3 flex flex-wrap gap-x-8 gap-y-2">{states.map(([label,value,color])=><div key={label} className="flex items-center gap-2">
          <span aria-hidden className={`h-3 w-3 rounded-full ${color}`}/><dt>{label}</dt><dd className="font-semibold text-navy-dark">{formatNumber(value)}</dd></div>)}</dl>
      </section>
    </div>}
  </div>);
}
