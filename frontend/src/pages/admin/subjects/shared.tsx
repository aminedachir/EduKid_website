import {CYCLES,levelCode} from '../../../api/children';
import type {SubjectLevel} from '../../../api/subjects';

export function StatusBadge({active}:{active:boolean}){
  return(<span className={`inline-flex items-center gap-1.5 whitespace-nowrap rounded-full px-3 py-1 text-sm font-semibold ${active?'bg-leaf-soft text-leaf-dark':'bg-slate-100 text-slate-600'}`}>
    <span aria-hidden className={`h-2 w-2 rounded-full ${active?'bg-leaf':'bg-slate-400'}`}/>{active?'Active':'Inactive'}</span>);
}

/** The levels as short codes, grouped by cycle. */
export function Levels({levels}:{levels:SubjectLevel[]}){
  if(!levels.length)return <span className="text-sm text-slate-500">Aucun niveau</span>;
  return(<span className="grid gap-1.5">{CYCLES.map(({value,label})=>{
    const own=levels.filter(level=>level.school_cycle===value);
    return own.length>0&&<span key={value} className="flex flex-wrap items-center gap-1">
      <span className="sr-only">{label} : </span>
      {own.map(level=><span key={level.school_grade} className="rounded-full bg-navy-soft px-2.5 py-0.5 text-sm font-semibold text-navy">
        {levelCode(value,level.school_grade)}</span>)}</span>;
  })}</span>);
}
