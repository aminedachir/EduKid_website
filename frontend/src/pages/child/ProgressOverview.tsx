import type {ProgressSummary} from '../../api/child';

const panel='rounded-3xl border border-navy/10 bg-white p-5 sm:p-6';

export default function ProgressOverview({data,failed,retry}:{data?:ProgressSummary;failed:boolean;retry:()=>void}){
  if(failed)return(<div className={`${panel} flex flex-col items-center gap-3 text-center`}>
    <p role="alert">Ta progression ne s’affiche pas pour le moment.</p>
    <button type="button" className="btn" onClick={retry}>Réessayer</button></div>);
  // Nothing to show while loading, or before there is any lesson.
  if(!data?.total)return null;
  const counts:[string,number][]=[[data.completed>1?'Leçons terminées':'Leçon terminée',data.completed],
    [data.in_progress>1?'Leçons en cours':'Leçon en cours',data.in_progress]];
  return(<section aria-labelledby="progression" className={`${panel} grid grid-cols-1 gap-4`}>
    <div className="flex flex-wrap items-baseline justify-between gap-2">
      <h2 id="progression" className="!text-2xl">Ma progression</h2>
      <p className="font-display text-3xl font-extrabold text-leaf-dark">{data.percentage} %</p>
    </div>
    <div role="progressbar" aria-labelledby="progression" aria-valuemin={0} aria-valuemax={100} aria-valuenow={data.percentage}
      className="h-4 overflow-hidden rounded-full bg-navy-soft"><div className="h-full rounded-full bg-leaf" style={{width:`${data.percentage}%`}}/></div>
    <ul className="grid grid-cols-2 gap-3 text-center">{counts.map(([label,value])=><li key={label} className="rounded-2xl bg-navy-soft p-3">
      <span className="block font-display text-2xl font-extrabold text-navy-dark">{value}</span>{label}</li>)}</ul>
  </section>);
}
