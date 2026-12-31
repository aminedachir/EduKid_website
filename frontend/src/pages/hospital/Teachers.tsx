import {useEffect,useState} from 'react';
import {listHospitalTeachers} from '../../api/hospital';
import type {StatusFilter} from '../../api/hospitals';
import Pager from '../../components/assignments/Pager';
import {teachingLabel} from '../../api/teaching';
import {InactiveTeacher,LoadFailed,panel,select,useLoad} from './groups/shared';

const PER_PAGE=20;

// Read-only: the administrator manages teachers and what they teach.
export default function Teachers(){
  const [search,setSearch]=useState('');
  const [filter,setFilter]=useState<{q:string;status:StatusFilter;page:number}>({q:'',status:'all',page:1});
  const list=useLoad(signal=>listHospitalTeachers(filter.q,filter.status,filter.page,PER_PAGE,signal),JSON.stringify(filter));
  useEffect(()=>{ // wait for a pause in typing before searching
    const timer=setTimeout(()=>setFilter(f=>f.q===search.trim()?f:{...f,q:search.trim(),page:1}),300);
    return()=>clearTimeout(timer);
  },[search]);
  useEffect(()=>{if(list.data&&!list.data.items.length&&list.data.page>1)setFilter(f=>({...f,page:list.data!.page-1}))},[list.data]);

  return(<div className="grid gap-4">
    <p>Vos enseignants, avec l’enseignement défini par l’administrateur.</p>
    <div className={`${panel} flex flex-col gap-3 p-4 md:flex-row`}>
      <input type="search" aria-label="Rechercher un enseignant" placeholder="Nom ou e-mail de l’enseignant" maxLength={200}
        value={search} onChange={e=>setSearch(e.target.value)} className={`${select} flex-1`}/>
      <select aria-label="État du compte" value={filter.status} className={select}
        onChange={e=>setFilter(f=>({...f,status:e.target.value as StatusFilter,page:1}))}>
        <option value="all">Tous les comptes</option><option value="active">Actifs</option><option value="inactive">Inactifs</option>
      </select>
    </div>
    {list.failure?<LoadFailed text="Impossible de charger les enseignants." retry={list.reload}/>
    :!list.data?<p role="status">Chargement des enseignants…</p>
    :!list.data.total?<p className={`${panel} px-6 py-12 text-center`}>{filter.q||filter.status!=='all'?'Aucun enseignant ne correspond à ces filtres.':'Aucun enseignant n’est encore rattaché à votre établissement.'}</p>
    :<><ul aria-label="Enseignants" aria-busy={list.loading} className={`grid gap-3 ${list.loading?'opacity-60':''}`}>{list.data.items.map(teacher=>
        <li key={teacher.id} className={`${panel} min-w-0 p-4`}>
          <div className="flex flex-wrap items-center gap-2"><h2 className="min-w-0 break-words !text-xl">{teacher.full_name}</h2>
            {!teacher.is_active&&<InactiveTeacher/>}</div>
          <p className="text-sm [overflow-wrap:anywhere]">{teacher.email}{teacher.specialization&&` · ${teacher.specialization}`}</p>
          <p className="mt-2 font-semibold !text-navy-dark">{teachingLabel(teacher)}</p>
        </li>)}</ul>
      <Pager page={filter.page} total={list.data.total} perPage={PER_PAGE} busy={list.loading} onPage={page=>setFilter(f=>({...f,page}))}/></>}
  </div>);
}
