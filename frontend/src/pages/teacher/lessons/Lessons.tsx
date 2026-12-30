import {useCallback,useEffect,useState} from 'react';
import {useNavigate} from 'react-router-dom';
import {BookOpen,CheckCircle2,Eye,Pencil,Plus,RefreshCw,Search,X} from 'lucide-react';
import {levelCode,levelLabel,LEVELS} from '../../../api/children';
import {listOwnAssignments} from '../../../api/assignments';
import {Lesson,LessonList,listOwnLessons,listOwnLessonSubjects,OwnLessonQuery,PER_PAGE} from '../../../api/lessons';
import {secondaryButton} from '../../../components/admin/Modal';
import {formatNumber} from '../../../components/admin/BarList';
import Mascot from '../../../components/Mascot';
import {LoadFailed,useLoad} from '../../hospital/groups/shared';
import {formatDay,STATUS,StatusBadge} from '../../admin/lessons/shared';
import ActionDialog from './ActionDialog';
import LessonDetails from './LessonDetails';
import LessonForm from './LessonForm';
import {rights,TEACHER_ACTIONS,TeacherAction} from './shared';

import {teacherPath} from '../../../components/teacher/nav';

const panel='rounded-3xl border border-navy/10 bg-white';
const EMPTY:OwnLessonQuery={q:'',subject:'',level:'',status:'',page:1};
type Dialog={type:'create'}|{type:'details';id:number}|{type:'edit';lesson:Lesson}|{type:'action';lesson:Lesson;action:TeacherAction};

export default function Lessons(){
  const navigate=useNavigate();
  const [search,setSearch]=useState('');
  const [query,setQuery]=useState<OwnLessonQuery>(EMPTY);
  const [data,setData]=useState<LessonList>();
  const [loading,setLoading]=useState(true);
  const [failed,setFailed]=useState(false);
  const [version,setVersion]=useState(0);
  const [dialog,setDialog]=useState<Dialog>();
  const [notice,setNotice]=useState('');
  const assignments=useLoad(listOwnAssignments,`assignments-${version}`);
  const lessonSubjects=useLoad(listOwnLessonSubjects,`subjects-${version}`);
  const reload=useCallback(()=>setVersion(n=>n+1),[]);
  const close=()=>setDialog(undefined);
  const filter=(change:Partial<OwnLessonQuery>)=>setQuery(current=>({...current,q:search.trim(),...change,page:1}));

  useEffect(()=>{ // wait for a pause in typing before searching
    const timer=setTimeout(()=>setQuery(current=>current.q===search.trim()?current:{...current,q:search.trim(),page:1}),300);
    return()=>clearTimeout(timer);
  },[search]);

  useEffect(()=>{
    const controller=new AbortController();
    setLoading(true);setFailed(false);
    listOwnLessons(query,controller.signal)
      .then(result=>{
        if(controller.signal.aborted)return;
        // The last row of a page may have left the current filter.
        if(!result.items.length&&result.page>1){setQuery(current=>({...current,page:current.page-1}));return}
        setData(result);setLoading(false);
      })
      .catch(()=>{if(!controller.signal.aborted){setFailed(true);setLoading(false)}});
    return()=>controller.abort();
  },[query,version]);

  function saved(message:string){close();setNotice(message);reload()}
  const open=(next:Dialog)=>{setNotice('');setDialog(next)};
  const reset=()=>{setSearch('');setQuery(EMPTY)};
  const filtered=(['q','subject','level','status'] as const).some(key=>query[key]!=='');
  const pages=data?Math.max(1,Math.ceil(data.total/PER_PAGE)):1;
  const canCreate=!!assignments.data?.some(a=>!a.issues.length);

  const subjects=[...new Map([...(assignments.data??[]).map(a=>a.subject),...(lessonSubjects.data??[])]
    .map(s=>[s.id,s.name] as const))].sort((a,b)=>a[1].localeCompare(b[1],'fr'));
  const selects:{key:'subject'|'level'|'status';label:string;all:string;options:[string,string][]}[]=[
    {key:'subject',label:'Matière',all:'Toutes les matières',options:subjects.map(([id,name])=>[String(id),name])},
    {key:'level',label:'Niveau scolaire',all:'Tous les niveaux',options:LEVELS.map(l=>[l.code,levelLabel(l.cycle,l.grade)])},
    {key:'status',label:'État',all:'Tous les états',options:Object.entries(STATUS).map(([value,s])=>[value,s.label])}];

  const actions=(lesson:Lesson)=>{
    const allowed=assignments.data?rights(lesson,assignments.data):undefined;
    const items=[
      {label:'Voir',icon:Eye,run:()=>open({type:'details',id:lesson.id})},
      {label:'Contenu, ressources et aperçu',icon:BookOpen,run:()=>navigate(`${teacherPath('lecons')}/${lesson.id}/contenu`)},
      ...(allowed?.edit?[{label:'Modifier',icon:Pencil,run:()=>open({type:'edit',lesson})}]:[]),
      ...(allowed?.actions??[]).map(action=>({label:TEACHER_ACTIONS[action].label,icon:TEACHER_ACTIONS[action].icon,
        run:()=>open({type:'action',lesson,action})}))];
    return(<div className="flex">{items.map(({label,icon:Icon,run})=><button key={label} type="button" title={label}
      aria-label={`${label} : ${lesson.title}`} onClick={run}
      className="grid h-11 w-11 place-items-center rounded-full text-navy transition-colors hover:bg-navy-soft"><Icon aria-hidden size={18}/></button>)}</div>);
  };
  const note=(lesson:Lesson)=>{
    const text=assignments.data&&rights(lesson,assignments.data).blocked;
    return text?<span className="mt-1 block text-sm font-normal text-slate-500">{text}</span>:null;
  };
  const level=(lesson:Lesson)=>levelCode(lesson.school_cycle,lesson.school_grade);

  return(<div className="grid gap-5">
    <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
      <p>Créez et organisez vos leçons.</p>
      <button type="button" disabled={!canCreate} className="btn shrink-0 justify-center gap-2 disabled:opacity-60" onClick={()=>open({type:'create'})}>
        <Plus aria-hidden size={18}/>Créer une leçon</button>
    </div>
    {assignments.failure?<LoadFailed text="Impossible de charger vos affectations. Les leçons sont en lecture seule." retry={assignments.reload}/>
      :assignments.data&&!canCreate&&<p className={`${panel} p-4`}>Pour créer une leçon, l’administrateur doit d’abord vous affecter une matière et un niveau.</p>}

    <div role="status">{notice&&<div className="flex items-center gap-3 rounded-2xl border border-leaf/30 bg-leaf-soft px-4 py-3 text-leaf-dark">
      <CheckCircle2 aria-hidden className="shrink-0"/><p className="min-w-0 flex-1 break-words !text-leaf-dark">{notice}</p>
      <button type="button" aria-label="Fermer le message" onClick={()=>setNotice('')} className="rounded-full p-1"><X aria-hidden size={18}/></button></div>}</div>

    <div className={`${panel} grid gap-3 p-4 sm:grid-cols-2 xl:grid-cols-4`}>
      <label className="relative min-w-0 self-end"><span className="sr-only">Rechercher par titre de leçon</span>
        <Search aria-hidden size={18} className="pointer-events-none absolute left-4 top-1/2 -translate-y-1/2 text-slate-400"/>
        <input type="search" maxLength={200} value={search} onChange={e=>setSearch(e.target.value)} placeholder="Rechercher un titre"
          className="min-h-[2.75rem] w-full rounded-full border border-navy/20 bg-white pl-11 pr-4"/></label>
      {selects.map(({key,label,all,options})=><label key={key} className="min-w-0 text-sm font-semibold text-navy-dark">{label}
        <select value={query[key]} onChange={e=>filter({[key]:e.target.value})} className="field bg-white">
          <option value="">{all}</option>
          {options.map(([value,text])=><option key={value} value={value}>{text}</option>)}
        </select></label>)}
    </div>

    {failed?<div className={`${panel} p-8 text-center`}><p role="alert">Impossible de charger vos leçons.</p>
      <button type="button" className="btn mt-5 gap-2" onClick={reload}><RefreshCw aria-hidden size={18}/>Réessayer</button></div>
    :!data?<div role="status" className="grid gap-3"><span className="sr-only">Chargement de vos leçons…</span>
      {[1,2,3].map(n=><div key={n} aria-hidden className="h-20 animate-pulse rounded-3xl bg-white motion-reduce:animate-none"/>)}</div>
    :<div aria-busy={loading} className={`grid gap-4 transition-opacity ${loading?'pointer-events-none opacity-60':''}`}>
      {data.total===0?<div className={`${panel} dots px-6 py-12 text-center`}>
        <Mascot mood="think" className="mx-auto w-24"/>
        <h2 className="mt-4 !text-2xl">{filtered?'Aucun résultat':'Aucune leçon pour le moment'}</h2>
        <p className="mx-auto mt-2 max-w-md">{filtered?'Aucune leçon ne correspond à cette recherche ou à ces filtres.':'Vos leçons apparaîtront ici après leur création.'}</p>
        {filtered&&<button type="button" className={`${secondaryButton} mt-6`} onClick={reset}>Effacer les filtres</button>}
      </div>:<>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <p className="text-sm text-slate-500">{formatNumber(data.total)} {data.total>1?'leçons':'leçon'}</p>
          {filtered&&<button type="button" className="text-sm font-semibold text-navy underline" onClick={reset}>Effacer les filtres</button>}
        </div>

        <div className={`${panel} hidden overflow-x-auto xl:block`}>
          <table className="w-full text-left">
            <caption className="sr-only">Liste de vos leçons</caption>
            <thead className="border-b border-navy/10 text-sm text-slate-500"><tr>
              {['Titre','Matière','Niveau','État','Mise à jour','Actions'].map(title=><th key={title} scope="col" className="px-4 py-3 font-semibold">{title}</th>)}</tr></thead>
            <tbody className="divide-y divide-navy/10">{data.items.map(lesson=><tr key={lesson.id} className="transition-colors hover:bg-navy-soft/40">
              <th scope="row" className="max-w-[18rem] break-words px-4 py-3 font-semibold text-navy-dark">{lesson.title}{note(lesson)}</th>
              <td className="break-words px-4 py-3">{lesson.subject.name}</td>
              <td className="px-4 py-3" title={levelLabel(lesson.school_cycle,lesson.school_grade)}>{level(lesson)}</td>
              <td className="px-4 py-3"><StatusBadge status={lesson.status}/></td>
              <td className="px-4 py-3">{formatDay(lesson.updated_at)}</td>
              <td className="px-2 py-3">{actions(lesson)}</td></tr>)}</tbody>
          </table>
        </div>

        <ul className="grid gap-4 md:grid-cols-2 xl:hidden">{data.items.map(lesson=><li key={lesson.id} className={`${panel} flex min-w-0 flex-col p-5`}>
          <div className="flex flex-wrap items-start justify-between gap-2">
            <h2 className="min-w-0 flex-1 break-words !text-lg">{lesson.title}</h2><StatusBadge status={lesson.status}/></div>
          <p className="mt-2 break-words text-sm">{lesson.subject.name}, {level(lesson)}</p>
          <p className="text-sm text-slate-500">Mise à jour le {formatDay(lesson.updated_at)}</p>
          {note(lesson)}
          <div className="mt-auto flex justify-end pt-3">{actions(lesson)}</div>
        </li>)}</ul>

        {pages>1&&<nav aria-label="Pagination" className="flex items-center justify-center gap-3">
          <button type="button" className={secondaryButton} disabled={query.page<=1||loading} onClick={()=>setQuery({...query,page:query.page-1})}>Précédent</button>
          <span className="text-sm">Page {query.page} sur {pages}</span>
          <button type="button" className={secondaryButton} disabled={query.page>=pages||loading} onClick={()=>setQuery({...query,page:query.page+1})}>Suivant</button></nav>}
      </>}
    </div>}

    {dialog?.type==='create'&&assignments.data&&<LessonForm assignments={assignments.data} onClose={close}
      onSaved={l=>saved(`La leçon « ${l.title} » a été enregistrée en brouillon.`)}/>}
    {dialog?.type==='edit'&&assignments.data&&<LessonForm lesson={dialog.lesson} assignments={assignments.data} onClose={close}
      onSaved={l=>saved(`« ${l.title} » a été mise à jour.`)}/>}
    {dialog?.type==='details'&&<LessonDetails id={dialog.id} assignments={assignments.data} onClose={close}
      onEdit={lesson=>setDialog({type:'edit',lesson})} onAction={(lesson,action)=>setDialog({type:'action',lesson,action})}/>}
    {dialog?.type==='action'&&<ActionDialog lesson={dialog.lesson} action={dialog.action} onClose={close}
      onDone={l=>saved(`La leçon « ${l.title} » a été ${TEACHER_ACTIONS[dialog.action].done}.`)}/>}
  </div>);
}
