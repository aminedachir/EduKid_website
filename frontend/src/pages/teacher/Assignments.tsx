import {listOwnTargets} from '../../api/teaching';
import BySubject from '../../components/teaching/BySubject';
import {LoadFailed,useLoad} from '../hospital/groups/shared';
import {panel} from './ProfileState';

// Read-only: the administrator defines the cycle and the category or subject.
export default function Assignments(){
  const list=useLoad(listOwnTargets,'teaching-targets');
  if(list.failure)return <LoadFailed text="Impossible de charger vos matières." retry={list.reload}/>;
  if(!list.data)return <p role="status" className={`${panel} animate-pulse`}>Chargement de vos matières…</p>;
  if(!list.data.length)return(<div className={`${panel} py-12 text-center`}><h2 className="!text-2xl">Aucune matière pour le moment</h2>
    <p className="mx-auto mt-2 max-w-md">Aucune matière active ne correspond à votre profil d’enseignement. Contactez l’administrateur.</p></div>);
  return <BySubject items={list.data}/>;
}
