import {useEffect,useState} from 'react';
import {Link,useNavigate,useSearchParams} from 'react-router-dom';
import {Plus,Search} from 'lucide-react';
import {GroupQuery,listGroups,listOwnTeachers,PER_PAGE} from '../../../api/groups';
import {LEVELS,levelLabel} from '../../../api/children';
import {secondaryButton} from '../../../components/admin/Modal';
import {formatNumber} from '../../../components/admin/BarList';
import Mascot from '../../../components/Mascot';
import GroupForm from './GroupForm';
import {InactiveTeacher,LoadFailed,panel,select,useLoad} from './shared';

// Filters live in the address, as on the children page.
function readQuery(params:URLSearchParams):GroupQuery{
  const level=params.get('level')??'',teacher=params.get('teacher')??'',page=Number(params.get('page'));
  return {q:(params.get('q')??'').slice(0,200),level:LEVELS.some(item=>item.code===level)?level:'',
    teacher:/^[1-9][0-9]{0,8}$/.test(teacher)?teacher:'',page:Number.isInteger(page)&&page>0&&page<=1000000?page:1};
}

export default function Groups(){
  const [params,setParams]=useSearchParams();
  const query=readQuery(params);
  const {q,level,teacher,page}=query;
  const navigate=useNavigate();
  const [search,setSearch]=useState(q);
  const [creating,setCreating]=useState(false);
  const list=useLoad(signal=>listGroups(query,signal),JSON.stringify(query));
  const teachers=useLoad(listOwnTeachers,'teachers');
  const data=list.data;

  function update(patch:Partial<GroupQuery>){
    const next={...query,q:search.trim(),page:1,...patch};
    setParams(Object.entries(next).filter(([key,value])=>value!==''&&!(key==='page'&&value===1))
      .map(([key,value])=>[key,String(value)] as [string,string]),{replace:true});
  }
  useEffect(()=>{
    if(search.trim()===q)return;
    const timer=setTimeout(()=>update({}),300);
    return()=>clearTimeout(timer);
  },[search,q,level,teacher,page]);
  useEffect(()=>{if(data&&!data.items.length&&data.page>1)update({page:Math.max(1,Math.ceil(data.total/data.per_page))})},[data]);

  const filtered=q!==''||level!==''||teacher!=='';
  const pages=data?Math.max(1,Math.ceil(data.total/PER_PAGE)):1;

  return(<div className="grid gap-5">
    <div className="flex flex-wrap items-center justify-between gap-3">
      <p>Chaque groupe réunit des enfants d’un même niveau autour d’un enseignant.</p>
      <button type="button" className="btn gap-2" onClick={()=>setCreating(true)}><Plus aria-hidden size={18}/>Créer un groupe</button>
    </div>

    <div className={`${panel} flex flex-col gap-3 p-4 lg:flex-row`}>
      <label className="relative min-w-0 flex-1"><span className="sr-only">Rechercher un groupe par son nom</span>
        <Search aria-hidden size={18} className="pointer-events-none absolute left-4 top-1/2 -translate-y-1/2 text-slate-400"/>
        <input type="search" maxLength={200} value={search} onChange={e=>setSearch(e.target.value)} placeholder="Nom du groupe"
          className="min-h-[2.75rem] w-full rounded-full border border-navy/20 bg-white pl-11 pr-4"/></label>
      <select aria-label="Filtrer par niveau" value={level} onChange={e=>update({level:e.target.value})} className={select}>
        <option value="">Tous les niveaux</option>
        {LEVELS.map(({code,cycle,grade})=><option key={code} value={code}>{levelLabel(cycle,grade)}</option>)}</select>
      <select aria-label="Filtrer par enseignant" value={teacher} onChange={e=>update({teacher:e.target.value})} className={select}>
        <option value="">Tous les enseignants</option>
        {teachers.data?.map(t=><option key={t.id} value={t.id}>{t.full_name}{t.is_active?'':' (inactif)'}</option>)}</select>
      {(filtered||search!=='')&&<button type="button" className={secondaryButton} onClick={()=>{setSearch('');setParams({},{replace:true})}}>Effacer les filtres</button>}
    </div>

    {list.failure?<LoadFailed text="Impossible de charger les groupes." retry={list.reload}/>
    :!data?<p role="status" className={`${panel} animate-pulse p-6`}>Chargement des groupes…</p>
    :data.total===0?<div className={`${panel} dots px-6 py-12 text-center`}>
      <Mascot mood="think" className="mx-auto w-24"/>
      <h2 className="mt-4 !text-2xl">{filtered?'Aucun résultat':'Aucun groupe pour le moment'}</h2>
      <p className="mx-auto mt-2 max-w-md">{filtered?'Aucun groupe ne correspond à cette recherche.':'Créez un premier groupe, puis ajoutez-y des enfants.'}</p></div>
    :<div aria-busy={list.loading} className="grid gap-4">
      <p className="text-sm text-slate-500">{formatNumber(data.total)} {data.total>1?'groupes':'groupe'}</p>
      <ul className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">{data.items.map(group=><li key={group.id} className="min-w-0">
        <Link to={String(group.id)} className={`${panel} group flex h-full flex-col gap-2 p-5 shadow-sm shadow-navy/10`}>
          <h2 className="break-words !text-xl group-hover:!text-leaf">{group.name}</h2>
          <p className="text-sm font-semibold text-navy">{levelLabel(group.school_cycle,group.school_grade)}</p>
          <p className="break-words text-sm">Enseignant : {group.teacher.full_name}</p>
          {!group.teacher.is_active&&<p><InactiveTeacher/></p>}
          <p className="mt-auto pt-2 font-semibold text-navy-dark">{group.children_count} {group.children_count>1?'enfants':'enfant'}</p>
        </Link></li>)}</ul>
      {pages>1&&<nav aria-label="Pagination" className="flex items-center justify-center gap-3">
        <button type="button" className={secondaryButton} disabled={page<=1||list.loading} onClick={()=>update({page:page-1})}>Précédent</button>
        <span className="text-sm">Page {page} sur {pages}</span>
        <button type="button" className={secondaryButton} disabled={page>=pages||list.loading} onClick={()=>update({page:page+1})}>Suivant</button></nav>}
    </div>}

    {creating&&<GroupForm onClose={()=>setCreating(false)} onSaved={saved=>navigate(String(saved.id))}/>}
  </div>);
}
