import {Fragment,useEffect,useState} from 'react';
import {Download,ExternalLink,FileText,Image,Link2,PlayCircle} from 'lucide-react';
import {levelLabel} from '../../api/children';
import type {Block,Resource,ResourceKind} from '../../api/lessonContent';
import type {Lesson} from '../../api/lessons';

export const KINDS:Record<ResourceKind,{label:string;icon:typeof FileText}>={
  pdf:{label:'Document PDF',icon:FileText},image:{label:'Image',icon:Image},
  video:{label:'Vidéo externe',icon:PlayCircle},link:{label:'Lien éducatif externe',icon:Link2}};

export const formatSize=(bytes:number)=>bytes<1024*1024?`${Math.max(1,Math.round(bytes/1024))} Ko`
  :`${(bytes/1024/1024).toLocaleString('fr-FR',{maximumFractionDigits:1})} Mo`;

/** **bold** and *italic*. Everything is rendered as text, never as HTML. */
function Rich({text}:{text:string}){
  return(<>{text.split(/(\*\*[^*\n]+\*\*|\*[^*\n]+\*)/).map((part,index)=>
    index%2===0?<Fragment key={index}>{part}</Fragment>
    :part.startsWith('**')?<strong key={index} className="font-bold">{part.slice(2,-2)}</strong>
    :<em key={index}>{part.slice(1,-1)}</em>)}</>);
}

function Content({block}:{block:Block}){
  if(block.type==='heading')return block.level===2
    ?<h2 className="mt-4 !text-2xl"><Rich text={block.text}/></h2>:<h3 className="mt-2"><Rich text={block.text}/></h3>;
  if(block.type==='paragraph')return <p className="whitespace-pre-line"><Rich text={block.text}/></p>;
  const List=block.ordered?'ol':'ul';
  return <List className={`grid gap-1 pl-6 ${block.ordered?'list-decimal':'list-disc'}`}>
    {block.items.map((item,index)=><li key={index}><Rich text={item}/></li>)}</List>;
}

type Load=(resourceId:number,signal?:AbortSignal)=>Promise<Blob>;

function Picture({resource,load}:{resource:Resource;load:Load}){
  const [source,setSource]=useState('');
  const [failed,setFailed]=useState(false);
  useEffect(()=>{
    const controller=new AbortController();
    let url='';
    setFailed(false);
    load(resource.id,controller.signal)
      .then(blob=>{if(!controller.signal.aborted){url=URL.createObjectURL(blob);setSource(url)}})
      .catch(()=>{if(!controller.signal.aborted)setFailed(true)});
    return()=>{controller.abort();if(url)URL.revokeObjectURL(url)};
  },[resource.id]);
  if(failed)return <p role="alert" className="!text-red-700">Impossible d’afficher cette image.</p>;
  if(!source)return <div role="status" className="h-40 animate-pulse rounded-2xl bg-navy-soft motion-reduce:animate-none"><span className="sr-only">Chargement de l’image…</span></div>;
  return <img src={source} alt={resource.name} className="max-h-[28rem] max-w-full rounded-2xl"/>;
}

const action='inline-flex min-h-[2.75rem] items-center gap-2 rounded-full bg-navy-soft px-5 font-semibold text-navy disabled:opacity-60';

function ResourceItem({resource,load}:{resource:Resource;load:Load}){
  const [busy,setBusy]=useState(false);
  const [failed,setFailed]=useState(false);
  const {label,icon:Icon}=KINDS[resource.kind];
  async function download(){
    setBusy(true);setFailed(false);
    try{
      const url=URL.createObjectURL(await load(resource.id));
      const link=document.createElement('a');
      link.href=url;link.download=`${resource.name}.pdf`;link.click();
      setTimeout(()=>URL.revokeObjectURL(url),60000);
    }catch{setFailed(true)}
    setBusy(false);
  }
  return(<li className="grid gap-3 rounded-2xl border border-navy/10 p-4">
    <div className="flex items-start gap-3"><Icon aria-hidden className="shrink-0 text-leaf-dark"/>
      <div className="min-w-0"><p className="break-words font-semibold !text-navy-dark">{resource.name}</p>
        <p className="text-sm text-slate-500">{label}{resource.size!==null&&`, ${formatSize(resource.size)}`}</p></div></div>
    {resource.kind==='image'?<Picture resource={resource} load={load}/>
    :resource.kind==='pdf'?<div><button type="button" className={action} disabled={busy} onClick={download}>
      <Download aria-hidden size={18}/>{busy?'Téléchargement…':'Télécharger le PDF'}</button></div>
    :<div className="min-w-0"><a href={resource.url!} target="_blank" rel="noopener noreferrer" className={action}>
      <ExternalLink aria-hidden size={18}/>{resource.kind==='video'?'Regarder la vidéo':'Ouvrir le lien'}</a>
      <p className="mt-1 break-all text-sm text-slate-500">{resource.url}</p></div>}
    {failed&&<p role="alert" className="text-sm !text-red-700">Le téléchargement a échoué. Réessayez.</p>}
  </li>);
}

/** The lesson as a learner reads it. No management controls: Phase 8 can reuse it. */
export default function LessonView({lesson,blocks,resources,load}:{lesson:Lesson;blocks:Block[];resources:Resource[];load:Load}){
  return(<article className="mx-auto w-full max-w-3xl break-words rounded-3xl border border-navy/10 bg-white p-5 text-lg sm:p-8">
    <p className="text-sm font-semibold text-leaf-dark">{lesson.subject.name}, {levelLabel(lesson.school_cycle,lesson.school_grade)}</p>
    <h1 className="mt-1 !text-3xl">{lesson.title}</h1>
    {lesson.description&&<p className="mt-3 whitespace-pre-line text-slate-500">{lesson.description}</p>}
    <div className="mt-6 grid gap-4">
      {blocks.length?blocks.map((block,index)=><Content key={index} block={block}/>)
        :<p className="text-base text-slate-500">Cette leçon n’a pas encore de contenu.</p>}
    </div>
    {resources.length>0&&<section aria-label="Ressources" className="mt-8 border-t border-navy/10 pt-6 text-base">
      <h2 className="!text-2xl">Ressources</h2>
      <ul className="mt-4 grid gap-3">{resources.map(resource=><ResourceItem key={resource.id} resource={resource} load={load}/>)}</ul>
    </section>}
  </article>);
}
