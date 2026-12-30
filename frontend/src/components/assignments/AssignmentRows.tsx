import type {ReactNode} from 'react';
import {levelLabel} from '../../api/children';
import type {Assignment} from '../../api/assignments';
import {Issues} from './shared';

export default function AssignmentRows({items,showHospital=false,actions}:{items:Assignment[];
  showHospital?:boolean;actions?:(item:Assignment)=>ReactNode}){
  return(<ul aria-label="Affectations" className="grid gap-3">{items.map(item=><li key={item.id}
    className="flex min-w-0 flex-col gap-3 rounded-3xl border border-navy/10 bg-white p-4 lg:flex-row lg:items-center">
    <div className="min-w-0 flex-1">
      <p className="break-words font-semibold !text-navy-dark">{item.teacher.full_name}</p>
      {showHospital&&<p className="break-words text-sm">{item.hospital?.institution_name??'Non affecté'}</p>}
    </div>
    <div className="min-w-0 flex-1">
      <p className="break-words font-semibold !text-navy">{item.subject.name}</p>
      <p className="text-sm">{levelLabel(item.school_cycle,item.school_grade)}</p>
    </div>
    <div className="lg:w-56"><Issues issues={item.issues}/></div>
    {actions?.(item)}
  </li>)}</ul>);
}
