import {listAssignments} from '../../../api/assignments';
import {BySubject} from '../../../components/assignments/shared';
import {LoadFailed,useLoad} from '../../hospital/groups/shared';

/** Read only: derived from the levels of the groups the hospital gave the teacher. */
export default function TeacherSubjects({teacherId}:{teacherId:number}){
  const list=useLoad(signal=>listAssignments({teacherId,perPage:100},signal),String(teacherId));
  return(<section className="mt-6">
    <h3 className="border-b border-navy/10 pb-2">Matières et niveaux</h3>
    <p className="mt-2 text-sm text-slate-500">D’après les niveaux de ses groupes, gérés par son établissement.</p>
    <div className="mt-3">{list.failure?<LoadFailed text="Impossible de charger les matières." retry={list.reload}/>
      :!list.data?<p role="status">Chargement…</p>
      :!list.data.total?<p>Aucun niveau : cet enseignant n’a pas encore de groupe.</p>:<BySubject items={list.data.items}/>}</div>
    {list.data&&list.data.total>list.data.items.length&&<p className="mt-2 text-sm">Seules les {list.data.items.length} premières sont affichées.</p>}
  </section>);
}
