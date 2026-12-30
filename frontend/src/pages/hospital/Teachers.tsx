import {useEffect,useState} from 'react';
import {Assignment,listHospitalAssignments} from '../../api/assignments';
import {listHospitalTeachers} from '../../api/hospital';
import type {StatusFilter} from '../../api/hospitals';
import Pager from '../../components/assignments/Pager';
import {BySubject} from '../../components/assignments/shared';
import {InactiveTeacher,LoadFailed,panel,select,useLoad} from './groups/shared';

const PER_PAGE=20;

// The server paginates: read every page, so that no teacher appears without a subject by mistake.
async function everyAssignment(signal:AbortSignal){
  const found:Assignment[]=[];
  for(let page=1;;page++){
    const data=await listHospitalAssignments({page,perPage:100},signal);
    found.push(...data.items);
    if(!data.items.length||found.length>=data.total)return found;
  }
}

// Read-only: the administrator manages teachers and their assignments.
export default function Teachers(){
  const [search,setSearch]=useState('');
  const [filter,setFilter]=useState<{q:string;status:StatusFilter;page:number}>({q:'',status:'all',page:1});
  const list=useLoad(signal=>listHospitalTeachers(filter.q,filter.status,filter.page,PER_PAGE,signal),JSON.stringify(filter));
  const assignments=useLoad(everyAssignment,'assignments');
  useEffect(()=>{ // wait for a pause in typing before searching
    const timer=setTimeout(()=>setFilter(f=>f.q===search.trim()?f:{...f,q:search.trim(),page:1}),300);
    return()=>clearTimeout(timer);
  },[search]);
  useEffect(()=>{if(list.data&&!list.data.items.length&&list.data.page>1)setFilter(f=>({...f,page:list.data!.page-1}))},[list.data]);

  const failed=list.failure||assignments.failure;
  return(<div className="grid gap-4">
    <p>Vos enseignants, avec les matières et niveaux définis par l’administrateur.</p>
    <div className={`${panel} flex flex-col gap-3 p-4 md:flex-row`}>
      <input type="search" aria-label="Rechercher un enseignant" placeholder="Nom ou e-mail de l’enseignant" maxLength={200}
        value={search} onChange={e=>setSearch(e.target.value)} className={`${select} flex-1`}/>
      <select aria-label="État du compte" value={filter.status} className={select}
        onChange={e=>setFilter(f=>({...f,status:e.target.value as StatusFilter,page:1}))}>
        <option value="all">Tous les comptes</option><option value="active">Actifs</option><option value="inactive">Inactifs</option>
      </select>
    </div>
    {failed?<LoadFailed text="Impossible de charger les enseignants." retry={()=>{list.reload();assignments.reload()}}/>
    :!list.data||!assignments.data?<p role="status">Chargement des enseignants…</p>
    :!list.data.total?<p className={`${panel} px-6 py-12 text-center`}>{filter.q||filter.status!=='all'?'Aucun enseignant ne correspond à ces filtres.':'Aucun enseignant n’est encore rattaché à votre établissement.'}</p>
    :<><ul aria-label="Enseignants" aria-busy={list.loading} className={`grid gap-3 ${list.loading?'opacity-60':''}`}>{list.data.items.map(teacher=>{
        const own=assignments.data!.filter(item=>item.teacher.id===teacher.id);
        return(<li key={teacher.id} className={`${panel} min-w-0 p-4`}>
          <div className="flex flex-wrap items-center gap-2"><h2 className="min-w-0 break-words !text-xl">{teacher.full_name}</h2>
            {!teacher.is_active&&<InactiveTeacher/>}</div>
          <p className="text-sm [overflow-wrap:anywhere]">{teacher.email}{teacher.specialization&&` · ${teacher.specialization}`}</p>
          <div className="mt-3">{own.length?<BySubject items={own}/>:<p>Aucune matière affectée.</p>}</div>
        </li>);})}</ul>
      <Pager page={filter.page} total={list.data.total} perPage={PER_PAGE} busy={list.loading} onPage={page=>setFilter(f=>({...f,page}))}/></>}
  </div>);
}
