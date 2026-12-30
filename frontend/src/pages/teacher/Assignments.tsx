import {listOwnAssignments} from '../../api/assignments';
import {BySubject} from '../../components/assignments/shared';
import {LoadFailed,useLoad} from '../hospital/groups/shared';
import {panel} from './ProfileState';

// Read-only: the administrator manages assignments.
export default function Assignments(){
  const list=useLoad(listOwnAssignments,'assignments');
  if(list.failure)return <LoadFailed text="Impossible de charger vos matières." retry={list.reload}/>;
  if(!list.data)return <p role="status" className={`${panel} animate-pulse`}>Chargement de vos matières…</p>;
  if(!list.data.length)return(<div className={`${panel} py-12 text-center`}><h2 className="!text-2xl">Aucune matière pour le moment</h2>
    <p className="mx-auto mt-2 max-w-md">L’administrateur ne vous a pas encore affecté de matière.</p></div>);
  return <BySubject items={list.data}/>;
}
