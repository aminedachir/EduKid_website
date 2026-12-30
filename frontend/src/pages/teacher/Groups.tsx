import {Link} from 'react-router-dom';
import {listTeacherGroups} from '../../api/teacher';
import {levelLabel} from '../../api/children';
import {LoadFailed,useLoad} from '../hospital/groups/shared';
import {panel} from './ProfileState';

export default function Groups(){
  const list=useLoad(listTeacherGroups,'groups');
  if(list.failure)return <LoadFailed text="Impossible de charger vos groupes." retry={list.reload}/>;
  if(!list.data)return <p role="status" className={`${panel} animate-pulse`}>Chargement de vos groupes…</p>;
  if(!list.data.length)return(<div className={`${panel} py-12 text-center`}><h2 className="!text-2xl">Aucun groupe pour le moment</h2>
    <p className="mx-auto mt-2 max-w-md">Votre établissement ne vous a pas encore affecté de groupe.</p></div>);
  return(<ul className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">{list.data.map(group=><li key={group.id} className="min-w-0">
    <Link to={String(group.id)} className={`${panel} group flex h-full flex-col gap-2 shadow-sm shadow-navy/10`}>
      <h2 className="break-words !text-xl group-hover:!text-leaf">{group.name}</h2>
      <p className="text-sm font-semibold text-navy">{levelLabel(group.school_cycle,group.school_grade)}</p>
      <p className="mt-auto pt-2 font-semibold text-navy-dark">{group.children_count} {group.children_count>1?'enfants':'enfant'}</p>
    </Link></li>)}</ul>);
}
