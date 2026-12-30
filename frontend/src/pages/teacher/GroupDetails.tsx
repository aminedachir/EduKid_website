import {Link,useParams} from 'react-router-dom';
import {ArrowLeft} from 'lucide-react';
import {getTeacherGroup} from '../../api/teacher';
import {levelLabel} from '../../api/children';
import {teacherPath} from '../../components/teacher/nav';
import StatusBadge from '../admin/hospitals/StatusBadge';
import {LoadFailed,useLoad} from '../hospital/groups/shared';
import {panel} from './ProfileState';

export default function GroupDetails(){
  const {groupId=''}=useParams();
  const id=/^[1-9][0-9]{0,8}$/.test(groupId)?Number(groupId):0;
  const {data,failure,reload}=useLoad(signal=>getTeacherGroup(id,signal),String(id));
  return(<div className="mx-auto grid max-w-2xl gap-5">
    <Link to={teacherPath('groupes')} className="flex items-center gap-2 justify-self-start font-semibold text-navy underline"><ArrowLeft aria-hidden size={18}/>Retour à mes groupes</Link>
    {failure==='missing'?<div className={`${panel} text-center`}><p role="alert">Ce groupe est introuvable.</p></div>
    :failure?<LoadFailed text="Impossible de charger ce groupe." retry={reload}/>
    :!data||data.id!==id?<p role="status" className={`${panel} animate-pulse`}>Chargement du groupe…</p>
    :<section aria-labelledby="group-name" className={panel}>
      <h2 id="group-name" className="break-words !text-2xl">{data.name}</h2>
      <p className="mt-1 font-semibold text-navy">{levelLabel(data.school_cycle,data.school_grade)}</p>
      {data.children.length===0?<p className="mt-4">Ce groupe ne contient pas encore d’enfants.</p>
      :<ul aria-label="Enfants du groupe" className="mt-4 divide-y divide-navy/10">{data.children.map(child=><li key={child.id} className="flex flex-wrap items-center gap-3 py-3">
        <div className="min-w-0 flex-1"><p className="break-words font-semibold text-navy-dark">{child.full_name}</p>
          <p className="text-sm">{levelLabel(child.school_cycle,child.school_grade)}</p></div>
        <StatusBadge active={child.is_active}/></li>)}</ul>}
    </section>}
  </div>);
}
