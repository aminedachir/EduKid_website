import {ReactNode,useEffect,useId,useRef} from 'react';
import {X} from 'lucide-react';

export const secondaryButton='inline-flex min-h-[2.75rem] items-center justify-center gap-2 rounded-full border border-navy/20 bg-white px-5 font-semibold text-navy hover:bg-navy-soft disabled:opacity-60';

// A native modal dialog: focus stays inside, Escape closes it, the page behind is inert.
export default function Modal({title,onClose,busy=false,children}:{title:string;onClose:()=>void;busy?:boolean;children:ReactNode}){
  const dialog=useRef<HTMLDialogElement>(null);
  const heading=useId();
  useEffect(()=>{
    const element=dialog.current!;
    const opener=document.activeElement as HTMLElement|null;
    element.showModal();
    return()=>{element.close();if(opener?.isConnected)opener.focus()};
  },[]);
  return(<dialog ref={dialog} aria-labelledby={heading} onCancel={e=>{e.preventDefault();if(!busy)onClose()}}
    className="m-auto max-h-[calc(100dvh-1.5rem)] w-[calc(100%-1.5rem)] max-w-xl overflow-y-auto rounded-3xl bg-white p-0 shadow-2xl backdrop:bg-navy-dark/50">
    <div className="p-5 sm:p-7">
      <div className="flex items-start justify-between gap-3">
        <h2 id={heading} className="min-w-0 break-words !text-2xl">{title}</h2>
        <button type="button" aria-label="Fermer" disabled={busy} onClick={onClose} className="shrink-0 rounded-full p-2 text-navy hover:bg-navy-soft disabled:opacity-50"><X aria-hidden size={20}/></button>
      </div>
      {children}
    </div>
  </dialog>);
}
