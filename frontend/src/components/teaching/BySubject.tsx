import {levelLabel} from '../../api/children';
import type {TeachingTarget} from '../../api/teaching';

/** The levels a teacher may write for, one block per subject. */
export default function BySubject({items}:{items:TeachingTarget[]}){
  const subjects=[...new Map(items.map(item=>[item.subject.id,item.subject])).values()];
  return(<ul className="grid gap-3">{subjects.map(subject=><li key={subject.id} className="min-w-0 rounded-2xl border border-navy/10 bg-white p-4">
    <h3 className="break-words">{subject.name}</h3>
    <ul className="mt-2 grid gap-1">{items.filter(item=>item.subject.id===subject.id).map(item=>
      <li key={item.school_grade} className="font-semibold text-navy-dark">{levelLabel(item.school_cycle,item.school_grade)}</li>)}</ul>
  </li>)}</ul>);
}
