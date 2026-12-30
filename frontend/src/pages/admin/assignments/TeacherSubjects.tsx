import {Link} from 'react-router-dom';
import {listAssignments} from '../../../api/assignments';
import {adminPath} from '../../../components/admin/nav';
import {BySubject} from '../../../components/assignments/shared';
import {LoadFailed,useLoad} from '../../hospital/groups/shared';

/** The assignments section of a teacher's record. */
export default function TeacherSubjects({teacherId}:{teacherId:number}){
  const list=useLoad(signal=>listAssignments({teacherId,perPage:100},signal),String(teacherId));
  return(<section className="mt-6">
    <h3 className="border-b border-navy/10 pb-2">Matières et niveaux</h3>
    <div className="mt-3">{list.failure?<LoadFailed text="Impossible de charger les affectations." retry={list.reload}/>
      :!list.data?<p role="status">Chargement…</p>
      :!list.data.total?<p>Aucune matière affectée.</p>:<BySubject items={list.data.items}/>}</div>
    {list.data&&list.data.total>list.data.items.length&&<p className="mt-2 text-sm">Seules les {list.data.items.length} premières sont affichées.</p>}
    <Link to={`${adminPath('affectations')}?enseignant=${teacherId}`} className="mt-3 inline-block font-semibold text-navy underline">Gérer les affectations</Link>
  </section>);
}
