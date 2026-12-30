import {useEffect,useState} from 'react';
import {Link,useNavigate,useParams} from 'react-router-dom';
import {ArrowLeft,Pencil,Trash2,UserPlus} from 'lucide-react';
import {assignChild,deleteGroup,getGroup} from '../../../api/groups';
import {listOwnChildren,OwnChild} from '../../../api/hospital';
import {levelLabel} from '../../../api/children';
import {secondaryButton} from '../../../components/admin/Modal';
import {hospitalPath} from '../../../components/hospital/nav';
import StatusBadge from '../../admin/hospitals/StatusBadge';
import Notice from '../children/Notice';
import AddChildDialog from './AddChildDialog';
import ConfirmDialog from './ConfirmDialog';
import GroupForm from './GroupForm';
import MoveDialog from './MoveDialog';
import {InactiveTeacher,LoadFailed,panel,useLoad} from './shared';

type Open={kind:'edit'|'delete'|'add'}|{kind:'move'|'remove';child:OwnChild};

export default function GroupDetails(){
  const {groupId=''}=useParams();
  // A new page state for each group.
  return <GroupPage key={groupId} id={/^[1-9][0-9]{0,8}$/.test(groupId)?Number(groupId):0}/>;
}

function GroupPage({id}:{id:number}){
  const navigate=useNavigate();
  const [page,setPage]=useState(1);
  const [open,setOpen]=useState<Open>();
  const [notice,setNotice]=useState('');
  const group=useLoad(signal=>getGroup(id,signal),String(id));
  const members=useLoad(signal=>listOwnChildren({q:'',status:'all',level:'',group:String(id),page},signal),`${id}|${page}`);
  const reload=()=>{group.reload();members.reload()};
  const close=()=>setOpen(undefined);
  const data=group.data;
  const pages=members.data?Math.max(1,Math.ceil(members.data.total/members.data.per_page)):1;
  useEffect(()=>{if(members.data&&!members.data.items.length&&page>1)setPage(pages)},[members.data]);

  return(<div className="mx-auto grid max-w-3xl gap-5">
    <Link to={hospitalPath('groupes')} className="flex items-center gap-2 justify-self-start font-semibold text-navy underline"><ArrowLeft aria-hidden size={18}/>Retour aux groupes</Link>
    <Notice text={notice} onClose={()=>setNotice('')}/>

    {group.failure==='missing'?<div className={`${panel} p-6 text-center`}><p role="alert">Ce groupe est introuvable.</p></div>
    :group.failure?<LoadFailed text="Impossible de charger ce groupe." retry={reload}/>
    :!data?<p role="status" className={`${panel} animate-pulse p-6`}>Chargement du groupe…</p>
    :<>
      <section aria-labelledby="group-name" className={`${panel} p-6`}>
        <h2 id="group-name" className="break-words !text-2xl">{data.name}</h2>
        <dl className="mt-4 grid gap-4 sm:grid-cols-3">{[['Niveau',levelLabel(data.school_cycle,data.school_grade)],
          ['Enseignant',data.teacher.full_name],['Effectif',`${data.children_count} ${data.children_count>1?'enfants':'enfant'}`]].map(([term,value])=>
          <div key={term} className="min-w-0"><dt className="text-sm text-slate-500">{term}</dt><dd className="font-semibold text-navy-dark [overflow-wrap:anywhere]">{value}</dd></div>)}</dl>
        {!data.teacher.is_active&&<div className="mt-4"><InactiveTeacher/>
          <p className="mt-2 text-sm">Aucun enfant ne peut être ajouté à ce groupe. Choisissez d’abord un enseignant actif avec « Modifier le groupe ».</p></div>}
        <div className="mt-5 flex flex-col gap-3 sm:flex-row sm:justify-end">
          <button type="button" className={secondaryButton} onClick={()=>setOpen({kind:'edit'})}><Pencil aria-hidden size={18}/>Modifier le groupe</button>
          <button type="button" className={secondaryButton} disabled={data.children_count>0} onClick={()=>setOpen({kind:'delete'})}><Trash2 aria-hidden size={18}/>Supprimer le groupe</button>
        </div>
        {data.children_count>0&&<p className="mt-2 text-sm text-slate-500 sm:text-right">Seul un groupe vide peut être supprimé.</p>}
      </section>

      <section aria-labelledby="members" className={`${panel} p-6`}>
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 id="members" className="!text-xl">Enfants du groupe</h2>
          <button type="button" className="btn gap-2 disabled:opacity-60" disabled={!data.teacher.is_active} onClick={()=>setOpen({kind:'add'})}><UserPlus aria-hidden size={18}/>Ajouter des enfants</button>
        </div>
        {members.failure?<p role="alert" className="mt-4">Impossible de charger les enfants.{' '}
            <button type="button" className="font-semibold text-navy underline" onClick={reload}>Réessayer</button></p>
        :!members.data?<p role="status" className="mt-4 animate-pulse">Chargement…</p>
        :members.data.total===0?<p className="mt-4">Ce groupe est vide.</p>
        :<ul aria-label="Membres du groupe" className="mt-3 divide-y divide-navy/10">{members.data.items.map(child=><li key={child.id} className="flex flex-wrap items-center gap-3 py-3">
          <Link to={`${hospitalPath('enfants')}/${child.id}`} className="min-w-0 flex-1 basis-40 break-words font-semibold text-navy-dark underline">{child.user.full_name}</Link>
          <StatusBadge active={child.user.is_active}/>
          <div className="flex gap-2">
            <button type="button" className={secondaryButton} aria-label={`Déplacer : ${child.user.full_name}`} onClick={()=>setOpen({kind:'move',child})}>Déplacer</button>
            <button type="button" className={secondaryButton} aria-label={`Retirer : ${child.user.full_name}`} onClick={()=>setOpen({kind:'remove',child})}>Retirer</button>
          </div></li>)}</ul>}
        {pages>1&&<nav aria-label="Pagination" className="mt-3 flex items-center justify-center gap-3">
          <button type="button" className={secondaryButton} disabled={page<=1||members.loading} onClick={()=>setPage(page-1)}>Précédent</button>
          <span className="text-sm">Page {page} sur {pages}</span>
          <button type="button" className={secondaryButton} disabled={page>=pages||members.loading} onClick={()=>setPage(page+1)}>Suivant</button></nav>}
      </section>

      {open?.kind==='edit'&&<GroupForm group={data} onClose={close} onSaved={()=>{close();setNotice('Le groupe est enregistré.');reload()}}/>}
      {open?.kind==='delete'&&<ConfirmDialog title="Supprimer ce groupe ?" action="Supprimer" run={()=>deleteGroup(data.id)} onClose={()=>{close();reload()}}
        onDone={()=>navigate(hospitalPath('groupes'))}><p>Le groupe « {data.name} » sera définitivement supprimé.</p></ConfirmDialog>}
      {open?.kind==='add'&&<AddChildDialog group={data} onClose={()=>{close();reload()}} onAdded={reload}/>}
      {open?.kind==='move'&&<MoveDialog child={open.child} onClose={()=>{close();reload()}}
        onDone={saved=>{close();setNotice(`« ${saved.user.full_name} » est maintenant dans « ${saved.group?.name} ».`);reload()}}/>}
      {open?.kind==='remove'&&<ConfirmDialog title="Retirer du groupe ?" action="Retirer" run={()=>assignChild(open.child.id,null)} onClose={()=>{close();reload()}}
        onDone={()=>{setNotice(`« ${open.child.user.full_name} » est maintenant non affecté.`);close();reload()}}>
        <p>« {open.child.user.full_name} » sera marqué « Non affecté ». Son compte n’est pas modifié.</p></ConfirmDialog>}
    </>}
  </div>);
}
