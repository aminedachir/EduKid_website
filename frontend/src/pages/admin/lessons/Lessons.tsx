import {useCallback,useEffect,useState} from 'react';
import {useNavigate} from 'react-router-dom';
import {BookOpen,CheckCircle2,Eye,Pencil,RefreshCw,Search,X} from 'lucide-react';
import {levelCode,levelLabel,LEVELS} from '../../../api/children';
import {getLessonFilterChoices,Lesson,LessonAction,LessonList,LessonQuery,listLessons,PER_PAGE} from '../../../api/lessons';
import {secondaryButton} from '../../../components/admin/Modal';
import {formatNumber} from '../../../components/admin/BarList';
import Mascot from '../../../components/Mascot';
import {useLoad} from '../../hospital/groups/shared';
import ActionDialog from './ActionDialog';
import LessonDetails from './LessonDetails';
import LessonForm from './LessonForm';
import Statistics from './Statistics';
import {ACTIONS,actionsFor,formatDay,STATUS,StatusBadge} from './shared';

import {adminPath} from '../../../components/admin/nav';

const panel='rounded-3xl border border-navy/10 bg-white';
const EMPTY:LessonQuery={q:'',teacher:'',subject:'',level:'',status:'',hospital:'',page:1};
type Dialog={type:'details';id:number}|{type:'edit';lesson:Lesson}|{type:'action';lesson:Lesson;action:LessonAction};

export default function Lessons(){
  const navigate=useNavigate();
  const [search,setSearch]=useState('');
  const [query,setQuery]=useState<LessonQuery>(EMPTY);
  const [data,setData]=useState<LessonList>();
  const [loading,setLoading]=useState(true);
  const [failed,setFailed]=useState(false);
  const [version,setVersion]=useState(0);
  const [dialog,setDialog]=useState<Dialog>();
  const [notice,setNotice]=useState('');
  const choices=useLoad(getLessonFilterChoices,'choices');
  const reload=useCallback(()=>setVersion(n=>n+1),[]);
  const close=()=>setDialog(undefined);
  const filter=(change:Partial<LessonQuery>)=>setQuery(current=>({...current,q:search.trim(),...change,page:1}));

  useEffect(()=>{ // wait for a pause in typing before searching
    const timer=setTimeout(()=>setQuery(current=>current.q===search.trim()?current:{...current,q:search.trim(),page:1}),300);
    return()=>clearTimeout(timer);
  },[search]);

  useEffect(()=>{
    const controller=new AbortController();
    setLoading(true);setFailed(false);
    listLessons(query,controller.signal)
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
  const filtered=(['q','teacher','subject','level','status','hospital'] as const).some(key=>query[key]!=='');
  const pages=data?Math.max(1,Math.ceil(data.total/PER_PAGE)):1;

  const selects:{key:'teacher'|'subject'|'level'|'status'|'hospital';label:string;all:string;options:[string,string][]}[]=[
    {key:'teacher',label:'Enseignant',all:'Tous les enseignants',options:(choices.data?.teachers??[]).map(c=>[String(c.id),c.name])},
    {key:'subject',label:'Matière',all:'Toutes les matières',options:(choices.data?.subjects??[]).map(c=>[String(c.id),c.name])},
    {key:'level',label:'Niveau scolaire',all:'Tous les niveaux',options:LEVELS.map(l=>[l.code,levelLabel(l.cycle,l.grade)])},
    {key:'status',label:'État',all:'Tous les états',options:Object.entries(STATUS).map(([value,s])=>[value,s.label])},
    {key:'hospital',label:'Hôpital',all:'Tous les hôpitaux',options:(choices.data?.hospitals??[]).map(c=>[String(c.id),c.name])}];

  const actions=(lesson:Lesson)=>{
    const items=[
      {label:'Voir',icon:Eye,run:()=>open({type:'details',id:lesson.id})},
      {label:'Contenu, ressources et aperçu',icon:BookOpen,run:()=>navigate(`${adminPath('lecons')}/${lesson.id}/contenu`)},
      ...(lesson.status!=='archived'?[{label:'Modifier',icon:Pencil,run:()=>open({type:'edit',lesson})}]:[]),
      ...actionsFor(lesson).map(action=>({label:ACTIONS[action].label,icon:ACTIONS[action].icon,run:()=>open({type:'action',lesson,action})}))];
    return(<div className="flex">{items.map(({label,icon:Icon,run})=><button key={label} type="button" title={label}
      aria-label={`${label} : ${lesson.title}`} onClick={run}
      className="grid h-10 w-10 place-items-center rounded-full text-navy transition-colors hover:bg-navy-soft"><Icon aria-hidden size={18}/></button>)}</div>);
  };
  const level=(lesson:Lesson)=>levelCode(lesson.school_cycle,lesson.school_grade);
  const hospital=(lesson:Lesson)=>lesson.hospital?.institution_name??'Aucun';

  return(<div className="grid gap-5">
    <p>Supervisez les leçons rédigées par les enseignants.</p>

    <div role="status">{notice&&<div className="flex items-center gap-3 rounded-2xl border border-leaf/30 bg-leaf-soft px-4 py-3 text-leaf-dark">
      <CheckCircle2 aria-hidden className="shrink-0"/><p className="min-w-0 flex-1 break-words !text-leaf-dark">{notice}</p>
      <button type="button" aria-label="Fermer le message" onClick={()=>setNotice('')} className="rounded-full p-1"><X aria-hidden size={18}/></button></div>}</div>

    <Statistics version={version}/>

    <div className={`${panel} grid gap-3 p-4 sm:grid-cols-2 xl:grid-cols-3`}>
      <label className="relative min-w-0 self-end"><span className="sr-only">Rechercher par titre de leçon</span>
        <Search aria-hidden size={18} className="pointer-events-none absolute left-4 top-1/2 -translate-y-1/2 text-slate-400"/>
        <input type="search" maxLength={200} value={search} onChange={e=>setSearch(e.target.value)} placeholder="Rechercher un titre"
          className="min-h-[2.75rem] w-full rounded-full border border-navy/20 bg-white pl-11 pr-4"/></label>
      {selects.map(({key,label,all,options})=><label key={key} className="min-w-0 text-sm font-semibold text-navy-dark">{label}
        <select value={query[key]} onChange={e=>filter({[key]:e.target.value})} className="field bg-white">
          <option value="">{all}</option>
          {options.map(([value,text])=><option key={value} value={value}>{text}</option>)}
        </select></label>)}
      {choices.failure&&<p role="alert" className="col-span-full text-sm !text-red-700">Certaines listes de filtres n’ont pas pu être chargées.{' '}
        <button type="button" className="font-semibold underline" onClick={choices.reload}>Réessayer</button></p>}
    </div>

    {failed?<div className={`${panel} p-8 text-center`}><p role="alert">Impossible de charger les leçons.</p>
      <button type="button" className="btn mt-5 gap-2" onClick={reload}><RefreshCw aria-hidden size={18}/>Réessayer</button></div>
    :!data?<div role="status" className="grid gap-3"><span className="sr-only">Chargement des leçons…</span>
      {[1,2,3].map(n=><div key={n} aria-hidden className="h-20 animate-pulse rounded-3xl bg-white motion-reduce:animate-none"/>)}</div>
    :<div aria-busy={loading} className={`grid gap-4 transition-opacity ${loading?'pointer-events-none opacity-60':''}`}>
      {data.total===0?<div className={`${panel} dots px-6 py-12 text-center`}>
        <Mascot mood="think" className="mx-auto w-24"/>
        <h2 className="mt-4 !text-2xl">{filtered?'Aucun résultat':'Aucune leçon pour le moment'}</h2>
        <p className="mx-auto mt-2 max-w-md">{filtered?'Aucune leçon ne correspond à cette recherche ou à ces filtres.':'Les leçons apparaîtront ici dès que les enseignants en auront créé.'}</p>
        {filtered&&<button type="button" className={`${secondaryButton} mt-6`} onClick={reset}>Effacer les filtres</button>}
      </div>:<>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <p className="text-sm text-slate-500">{formatNumber(data.total)} {data.total>1?'leçons':'leçon'}</p>
          {filtered&&<button type="button" className="text-sm font-semibold text-navy underline" onClick={reset}>Effacer les filtres</button>}
        </div>

        <div className={`${panel} hidden overflow-x-auto xl:block`}>
          <table className="w-full text-left text-sm">
            <caption className="sr-only">Liste des leçons</caption>
            <thead className="border-b border-navy/10 text-slate-500"><tr>
              {['Titre','Enseignant','Matière','Niveau','Hôpital','État','Créée le','Actions'].map(title=><th key={title} scope="col" className="px-3 py-3 font-semibold">{title}</th>)}</tr></thead>
            <tbody className="divide-y divide-navy/10">{data.items.map(lesson=><tr key={lesson.id} className="transition-colors hover:bg-navy-soft/40">
              <th scope="row" className="max-w-[14rem] break-words px-3 py-3 font-semibold text-navy-dark">{lesson.title}</th>
              <td className="break-words px-3 py-3">{lesson.teacher.full_name}</td>
              <td className="break-words px-3 py-3">{lesson.subject.name}</td>
              <td className="px-3 py-3" title={levelLabel(lesson.school_cycle,lesson.school_grade)}>{level(lesson)}</td>
              <td className="break-words px-3 py-3">{hospital(lesson)}</td>
              <td className="px-3 py-3"><StatusBadge status={lesson.status}/></td>
              <td className="px-3 py-3">{formatDay(lesson.created_at)}</td>
              <td className="px-1 py-3">{actions(lesson)}</td></tr>)}</tbody>
          </table>
        </div>

        <ul className="grid gap-4 md:grid-cols-2 xl:hidden">{data.items.map(lesson=><li key={lesson.id} className={`${panel} flex min-w-0 flex-col p-5`}>
          <div className="flex flex-wrap items-start justify-between gap-2">
            <h2 className="min-w-0 flex-1 break-words !text-lg">{lesson.title}</h2><StatusBadge status={lesson.status}/></div>
          <dl className="mt-3 grid grid-cols-[auto_1fr] gap-x-3 gap-y-1 text-sm">
            {[['Enseignant',lesson.teacher.full_name],['Matière',lesson.subject.name],['Niveau',level(lesson)],
              ['Hôpital',hospital(lesson)],['Créée le',formatDay(lesson.created_at)]].map(([term,value])=>
              <div key={term} className="contents"><dt className="text-slate-500">{term}</dt><dd className="min-w-0 break-words font-semibold text-navy-dark">{value}</dd></div>)}
          </dl>
          <div className="mt-auto flex justify-end pt-3">{actions(lesson)}</div>
        </li>)}</ul>

        {pages>1&&<nav aria-label="Pagination" className="flex items-center justify-center gap-3">
          <button type="button" className={secondaryButton} disabled={query.page<=1||loading} onClick={()=>setQuery({...query,page:query.page-1})}>Précédent</button>
          <span className="text-sm">Page {query.page} sur {pages}</span>
          <button type="button" className={secondaryButton} disabled={query.page>=pages||loading} onClick={()=>setQuery({...query,page:query.page+1})}>Suivant</button></nav>}
      </>}
    </div>}

    {dialog?.type==='details'&&<LessonDetails id={dialog.id} onClose={close}
      onEdit={lesson=>setDialog({type:'edit',lesson})} onAction={(lesson,action)=>setDialog({type:'action',lesson,action})}/>}
    {dialog?.type==='edit'&&<LessonForm lesson={dialog.lesson} onClose={close} onSaved={l=>saved(`« ${l.title} » a été mise à jour.`)}/>}
    {dialog?.type==='action'&&<ActionDialog lesson={dialog.lesson} action={dialog.action} onClose={close}
      onDone={l=>saved(`La leçon « ${l.title} » a été ${ACTIONS[dialog.action].done}.`)}/>}
  </div>);
}
