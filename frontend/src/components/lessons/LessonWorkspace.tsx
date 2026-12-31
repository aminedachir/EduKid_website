import {ReactNode,useMemo,useState} from 'react';
import {Link} from 'react-router-dom';
import {ArrowLeft,CheckCircle2} from 'lucide-react';
import {contentApi,ContentApi,LessonContent} from '../../api/lessonContent';
import {FORMATS,Lesson} from '../../api/lessons';
import {LoadFailed,useLoad} from '../../pages/hospital/groups/shared';
import {useLeaveGuard} from '../../pages/hospital/children/useLeaveGuard';
import {StatusBadge} from '../../pages/admin/lessons/shared';
import Modal,{secondaryButton} from '../admin/Modal';
import ContentEditor,{toBlocks,toDrafts} from './ContentEditor';
import {contentError} from './errors';
import LessonView from './LessonView';
import ResourceManager from './ResourceManager';

const TABS=[['content','Contenu'],['resources','Ressources'],['preview','Aperçu']] as const;
type Tab=typeof TABS[number][0];

type Props={
  editable:boolean;notice?:string; // notice says why the lesson is read-only
  publish?:(lesson:Lesson,close:()=>void,published:(saved:Lesson)=>void)=>ReactNode};

function Editor({initial,client,editable,notice,publish}:Props&{initial:LessonContent;client:ContentApi}){
  const [content,setContent]=useState(initial);
  const [drafts,setDrafts]=useState(()=>toDrafts(initial.blocks));
  const [tab,setTab]=useState<Tab>(!editable?'preview':initial.lesson.content_format==='pdf'||initial.lesson.content_format==='video'?'resources':'content');
  const [busy,setBusy]=useState(false);
  const [message,setMessage]=useState('');
  const [failure,setFailure]=useState('');
  const [publishing,setPublishing]=useState(false);
  const blocks=toBlocks(drafts);
  const dirty=editable&&JSON.stringify(blocks)!==JSON.stringify(toBlocks(toDrafts(content.blocks)));
  const {leave,stay}=useLeaveGuard(dirty);
  const {lesson}=content;
  const format=lesson.content_format;
  // PDF and video lessons have no written content.
  const tabs=TABS.filter(([value])=>value!=='content'||!format||format==='text');

  async function save(){
    setBusy(true);setFailure('');setMessage('');
    try{
      const saved=await client.save(blocks);
      setContent(saved);setDrafts(toDrafts(saved.blocks));setMessage('Le contenu a été enregistré.');
    }catch(error){setFailure(contentError(error))}
    setBusy(false);
  }
  // Resource changes keep the text being written.
  const resourcesChanged=(next:LessonContent)=>setContent(current=>({...next,blocks:current.blocks}));

  return(<div className="grid gap-4">
    <div className="flex flex-wrap items-center justify-between gap-3">
      <div className="min-w-0"><h2 className="break-words !text-2xl">{lesson.title}</h2>
        <div className="mt-2"><StatusBadge status={lesson.status}/></div></div>
      {publish&&lesson.status==='draft'&&editable&&<button type="button" className="btn disabled:opacity-60" disabled={dirty} onClick={()=>setPublishing(true)}>Publier</button>}
    </div>
    {format&&<p className="text-sm">Format : {FORMATS[format]}</p>}
    {notice&&<p className="rounded-2xl bg-navy-soft px-4 py-3">{notice}</p>}
    {editable&&lesson.status==='published'&&<p className="rounded-2xl bg-navy-soft px-4 py-3">Cette leçon est publiée : vos enregistrements la modifient directement.</p>}

    {editable&&<div role="group" aria-label="Sections de la leçon" className="flex rounded-full bg-navy-soft p-1 sm:w-fit">{tabs.map(([value,label])=>
      <button key={value} type="button" aria-pressed={tab===value} onClick={()=>setTab(value)}
        className={`min-h-[2.5rem] flex-1 rounded-full px-5 font-semibold transition-colors ${tab===value?'bg-white text-navy-dark shadow-sm':'text-navy'}`}>{label}</button>)}</div>}

    <div role="status">{message&&!dirty&&<p className="flex items-center gap-2 !text-leaf-dark"><CheckCircle2 aria-hidden size={18}/>{message}</p>}</div>
    {failure&&<p role="alert" className="!text-red-700">{failure}</p>}
    {dirty&&<div className="sticky top-20 z-10 flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-navy/20 bg-white px-4 py-3 shadow-md">
      <span>Contenu non enregistré</span>
      <button type="button" className="btn disabled:opacity-60" disabled={busy} onClick={save}>{busy?'Enregistrement…':'Enregistrer le contenu'}</button></div>}

    {tab==='content'?<ContentEditor drafts={drafts} onChange={setDrafts}/>
    :tab==='resources'?<ResourceManager client={client} format={format} resources={content.resources} onChanged={resourcesChanged}/>
    :<LessonView lesson={lesson} blocks={editable?blocks:content.blocks} resources={content.resources} load={client.file}
      emptyText={content.resources.length?'Le contenu de cette leçon se trouve dans les ressources ci-dessous.':undefined}/>}

    {publishing&&publish?.(lesson,()=>setPublishing(false),saved=>{
      setContent(current=>({...current,lesson:saved}));setPublishing(false);setMessage('La leçon a été publiée.')})}
    {leave&&<Modal title="Quitter sans enregistrer ?" onClose={stay}>
      <p className="mt-4">Le contenu non enregistré sera perdu.</p>
      <div className="mt-6 flex flex-col-reverse gap-3 sm:flex-row sm:justify-end">
        <button type="button" className={secondaryButton} onClick={stay}>Rester</button>
        <button type="button" className="btn justify-center" onClick={leave}>Quitter</button></div></Modal>}
  </div>);
}

/** Content, resources and preview of one lesson, for its teacher or the administrator. */
export default function LessonWorkspace({base,id,back,access,...props}:{base:string;id:number;back:string;
  access:(lesson:Lesson)=>{editable:boolean;notice?:string}}&Pick<Props,'publish'>){
  const client=useMemo(()=>contentApi(base,id),[base,id]);
  const {data,failure,reload}=useLoad(client.load,`${base}-${id}`);
  return(<div className="grid gap-4">
    <Link to={back} className="inline-flex w-fit items-center gap-2 font-semibold text-navy"><ArrowLeft aria-hidden size={18}/>Retour aux leçons</Link>
    {failure?(failure==='missing'?<p role="alert">Cette leçon n’existe pas ou ne vous appartient pas.</p>
      :<LoadFailed text="Impossible de charger la leçon." retry={reload}/>)
    :!data||data.lesson.id!==id?<p role="status">Chargement de la leçon…</p>
    :<Editor key={`${base}-${id}`} initial={data} client={client} {...access(data.lesson)} {...props}/>}
  </div>);
}
