import {levelCode,levelLabel} from '../../../api/children';
import {getLessonStatistics,LessonStatus} from '../../../api/lessons';
import {formatNumber} from '../../../components/admin/BarList';
import {LoadFailed,useLoad} from '../../hospital/groups/shared';
import {STATUS} from './shared';

const panel='rounded-3xl border border-navy/10 bg-white';
const STATUSES=Object.keys(STATUS) as LessonStatus[];

/** Platform-wide counts: the list filters below do not change them. */
export default function Statistics({version}:{version:number}){
  const {data,failure,reload}=useLoad(getLessonStatistics,String(version));
  if(failure)return <div className={`${panel} p-5`}><LoadFailed text="Impossible de charger les statistiques des leçons." retry={reload}/></div>;
  if(!data)return(<div role="status" className="grid grid-cols-2 gap-3 lg:grid-cols-4"><span className="sr-only">Chargement des statistiques…</span>
    {[1,2,3,4].map(n=><div key={n} aria-hidden className="h-24 animate-pulse rounded-3xl bg-white motion-reduce:animate-none"/>)}</div>);

  const cards=[['Total des leçons',data.totals.total],...STATUSES.map(s=>[STATUS[s].plural,data.totals[s]] as const)] as const;
  return(<section aria-label="Statistiques des leçons" className="grid gap-3">
    <dl className="grid grid-cols-2 gap-3 lg:grid-cols-4">{cards.map(([label,value])=>
      <div key={label} className={`${panel} p-4 sm:p-5`}><dt className="text-sm text-slate-500">{label}</dt>
        <dd className="mt-1 text-3xl font-bold text-navy-dark">{formatNumber(value)}</dd></div>)}</dl>

    <details className={`${panel} px-5 py-4`}>
      <summary className="cursor-pointer font-semibold text-navy-dark">Répartition par matière et niveau scolaire</summary>
      {!data.groups.length?<p className="mt-3">Aucune leçon à répartir pour le moment.</p>
      :<div className="mt-3 max-h-80 overflow-auto"><table className="w-full min-w-[34rem] text-left">
        <caption className="sr-only">Nombre de leçons par matière, niveau et état</caption>
        <thead className="border-b border-navy/10 text-sm text-slate-500"><tr>
          {['Matière','Niveau',...STATUSES.map(s=>STATUS[s].plural),'Total'].map(title=><th key={title} scope="col" className="px-3 py-2 font-semibold">{title}</th>)}</tr></thead>
        <tbody className="divide-y divide-navy/10">{data.groups.map(group=>
          <tr key={`${group.subject.id}-${group.school_cycle}-${group.school_grade}`}>
            <th scope="row" className="break-words px-3 py-2 font-semibold text-navy-dark">{group.subject.name}</th>
            <td className="px-3 py-2" title={levelLabel(group.school_cycle,group.school_grade)}>{levelCode(group.school_cycle,group.school_grade)}</td>
            {STATUSES.map(s=><td key={s} className="px-3 py-2">{formatNumber(group[s])}</td>)}
            <td className="px-3 py-2 font-semibold text-navy-dark">{formatNumber(group.total)}</td></tr>)}</tbody>
      </table></div>}
    </details>
  </section>);
}
