import {useRef} from 'react';
import {ArrowDown,ArrowUp,Bold,Italic,Plus,Trash2} from 'lucide-react';
import type {Block} from '../../api/lessonContent';
import {secondaryButton} from '../admin/Modal';

export type BlockType='heading'|'subheading'|'paragraph'|'bullets'|'numbers';
export type Draft={key:number;type:BlockType;text:string}; // a list has one item per line

const TYPES:Record<BlockType,{label:string;max:number;rows:number}>={
  heading:{label:'Titre',max:200,rows:1},subheading:{label:'Sous-titre',max:200,rows:1},
  paragraph:{label:'Paragraphe',max:5000,rows:5},bullets:{label:'Liste à puces',max:5000,rows:4},
  numbers:{label:'Liste numérotée',max:5000,rows:4}};

let lastKey=0;
const nextKey=()=>++lastKey;

export const toDrafts=(blocks:Block[]):Draft[]=>blocks.map(block=>
  block.type==='heading'?{key:nextKey(),type:block.level===2?'heading':'subheading',text:block.text}
  :block.type==='paragraph'?{key:nextKey(),type:'paragraph',text:block.text}
  :{key:nextKey(),type:block.ordered?'numbers':'bullets',text:block.items.join('\n')});

/** Empty blocks are left out. */
export const toBlocks=(drafts:Draft[])=>drafts.flatMap(({type,text}):Block[]=>{
  const value=text.trim();
  if(!value)return [];
  if(type==='paragraph')return [{type,text:value}];
  if(type==='heading'||type==='subheading')return [{type:'heading',level:type==='heading'?2:3,text:value}];
  return [{type:'list',ordered:type==='numbers',items:value.split('\n').map(line=>line.trim()).filter(Boolean)}];
});

const icon='grid h-11 w-11 place-items-center rounded-full text-navy hover:bg-navy-soft disabled:opacity-40';

function BlockEditor({draft,index,count,onChange,onMove,onRemove}:{draft:Draft;index:number;count:number;
  onChange:(text:string)=>void;onMove:(step:number)=>void;onRemove:()=>void}){
  const area=useRef<HTMLTextAreaElement>(null);
  const {label,max,rows}=TYPES[draft.type];
  const name=`${label} (bloc ${index+1})`;

  function format(mark:string){
    const field=area.current!;
    const {selectionStart:from,selectionEnd:to}=field;
    const chosen=draft.text.slice(from,to)||'texte';
    onChange(draft.text.slice(0,from)+mark+chosen+mark+draft.text.slice(to));
    requestAnimationFrame(()=>{field.focus();field.setSelectionRange(from+mark.length,from+mark.length+chosen.length)});
  }

  return(<li className="rounded-3xl border border-navy/10 bg-white p-4">
    <div className="flex flex-wrap items-center gap-1">
      <span className="mr-auto font-semibold text-navy-dark">{label}</span>
      <button type="button" className={icon} title="Gras" aria-label={`Gras : ${name}`} onClick={()=>format('**')}><Bold aria-hidden size={18}/></button>
      <button type="button" className={icon} title="Italique" aria-label={`Italique : ${name}`} onClick={()=>format('*')}><Italic aria-hidden size={18}/></button>
      <button type="button" className={icon} title="Monter" aria-label={`Monter : ${name}`} disabled={index===0} onClick={()=>onMove(-1)}><ArrowUp aria-hidden size={18}/></button>
      <button type="button" className={icon} title="Descendre" aria-label={`Descendre : ${name}`} disabled={index===count-1} onClick={()=>onMove(1)}><ArrowDown aria-hidden size={18}/></button>
      <button type="button" className={icon} title="Supprimer" aria-label={`Supprimer : ${name}`} onClick={onRemove}><Trash2 aria-hidden size={18}/></button>
    </div>
    <textarea ref={area} aria-label={name} rows={rows} maxLength={max} value={draft.text} onChange={e=>onChange(e.target.value)} className="field"/>
    {(draft.type==='bullets'||draft.type==='numbers')&&<p className="mt-1 text-sm text-slate-500">Un élément par ligne (50 au maximum, 1 000 caractères chacun).</p>}
  </li>);
}

export default function ContentEditor({drafts,onChange}:{drafts:Draft[];onChange:(drafts:Draft[])=>void}){
  const move=(index:number,step:number)=>{
    const next=[...drafts];
    [next[index],next[index+step]]=[next[index+step],next[index]];
    onChange(next);
  };
  return(<div className="grid gap-3">
    {drafts.length?<ol className="grid gap-3">{drafts.map((draft,index)=><BlockEditor key={draft.key} draft={draft} index={index} count={drafts.length}
      onChange={text=>onChange(drafts.map(d=>d.key===draft.key?{...d,text}:d))} onMove={step=>move(index,step)}
      onRemove={()=>onChange(drafts.filter(d=>d.key!==draft.key))}/>)}</ol>
    :<p className="rounded-3xl border border-dashed border-navy/20 p-6 text-center">Ajoutez un premier bloc pour rédiger la leçon.</p>}
    <div role="group" aria-label="Ajouter un bloc" className="flex flex-wrap gap-2">{(Object.keys(TYPES) as BlockType[]).map(type=>
      <button key={type} type="button" className={secondaryButton} disabled={drafts.length>=200}
        onClick={()=>onChange([...drafts,{key:nextKey(),type,text:''}])}><Plus aria-hidden size={16}/>{TYPES[type].label}</button>)}</div>
  </div>);
}
