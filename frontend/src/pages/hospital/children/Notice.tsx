import {CheckCircle2,X} from 'lucide-react';

export default function Notice({text,onClose}:{text:string;onClose:()=>void}){
  return(<div role="status">{text&&<div className="flex items-center gap-3 rounded-2xl border border-leaf/30 bg-leaf-soft px-4 py-3 text-leaf-dark">
    <CheckCircle2 aria-hidden className="shrink-0"/><p className="min-w-0 flex-1 break-words !text-leaf-dark">{text}</p>
    <button type="button" aria-label="Fermer le message" onClick={onClose} className="rounded-full p-1"><X aria-hidden size={18}/></button></div>}</div>);
}
export const statusMessage=(name:string,active:boolean)=>`Le compte de « ${name} » est ${active?'activé':'désactivé'}.`;
