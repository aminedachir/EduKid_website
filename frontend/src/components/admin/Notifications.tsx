import {useEffect,useRef,useState} from 'react';
import {Bell} from 'lucide-react';

// Interface only: there is no notification service yet, so no count or badge.
export default function Notifications(){
  const [open,setOpen]=useState(false);
  const root=useRef<HTMLDivElement>(null),trigger=useRef<HTMLButtonElement>(null);
  useEffect(()=>{
    if(!open)return;
    const outside=(e:Event)=>{if(!root.current?.contains(e.target as Node))setOpen(false)};
    const escape=(e:KeyboardEvent)=>{if(e.key==='Escape'){setOpen(false);trigger.current?.focus()}};
    document.addEventListener('pointerdown',outside);document.addEventListener('focusin',outside);
    document.addEventListener('keydown',escape);
    return()=>{document.removeEventListener('pointerdown',outside);document.removeEventListener('focusin',outside);
      document.removeEventListener('keydown',escape)};
  },[open]);
  return(<div ref={root} className="sm:relative">
    <button ref={trigger} type="button" aria-label="Notifications" aria-expanded={open} aria-controls="admin-notifications" onClick={()=>setOpen(!open)}
      className="grid h-11 w-11 place-items-center rounded-full border border-navy/15 bg-white text-navy hover:bg-navy-soft"><Bell aria-hidden size={20}/></button>
    <div id="admin-notifications" hidden={!open} className="absolute inset-x-4 top-full z-30 mt-2 rounded-2xl border border-navy/10 bg-white p-5 shadow-xl shadow-navy/15 sm:left-auto sm:right-0 sm:w-72">
      <h2 className="!text-lg">Notifications</h2>
      <p className="mt-2 text-sm">Les notifications ne sont pas encore disponibles.</p>
    </div>
  </div>);
}
