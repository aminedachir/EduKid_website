import {useEffect,useState} from 'react';
import {listHospitalAssignments,PER_PAGE} from '../../api/assignments';
import AssignmentRows from '../../components/assignments/AssignmentRows';
import Pager from '../../components/assignments/Pager';
import {LevelFilter} from '../../components/assignments/shared';
import {LoadFailed,panel,select,useLoad} from './groups/shared';

// Read-only: follows from the groups and their teachers.
export default function Assignments(){
  const [search,setSearch]=useState('');
  const [filter,setFilter]=useState({q:'',level:'',page:1});
  const list=useLoad(signal=>listHospitalAssignments(filter,signal),JSON.stringify(filter));
  useEffect(()=>{
    const timer=setTimeout(()=>setFilter(f=>f.q===search.trim()?f:{...f,q:search.trim(),page:1}),300);
    return()=>clearTimeout(timer);
  },[search]);
  useEffect(()=>{if(list.data&&!list.data.items.length&&list.data.page>1)setFilter(f=>({...f,page:list.data!.page-1}))},[list.data]);

  return(<div className="grid gap-4">
    <p>Matières et niveaux de vos enseignants, d’après les groupes que vous leur confiez.</p>
    <div className={`${panel} flex flex-col gap-3 p-4 md:flex-row`}>
      <input type="search" aria-label="Rechercher un enseignant" placeholder="Nom ou e-mail de l’enseignant" maxLength={200}
        value={search} onChange={e=>setSearch(e.target.value)} className={`${select} flex-1`}/>
      <LevelFilter value={filter.level} onChange={level=>setFilter(f=>({...f,level,page:1}))}/>
    </div>
    {list.failure?<LoadFailed text="Impossible de charger les matières." retry={list.reload}/>
    :!list.data?<p role="status">Chargement des matières…</p>
    :!list.data.total?<p className={`${panel} px-6 py-12 text-center`}>{filter.q||filter.level?'Aucun résultat pour ces filtres.':'Confiez un groupe à un enseignant pour voir ses matières et niveaux.'}</p>
    :<><AssignmentRows items={list.data.items}/>
      <Pager page={filter.page} total={list.data.total} perPage={PER_PAGE} busy={list.loading} onPage={page=>setFilter(f=>({...f,page}))}/></>}
  </div>);
}
