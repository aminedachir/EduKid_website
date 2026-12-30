import {BookOpen,CheckCircle2,Circle} from 'lucide-react';
import type {ProgressStatus} from '../../api/child';

// Words and an icon, so the status never depends on colour alone.
const STATUS={
  NOT_STARTED:{label:'Pas commencée',icon:Circle,tone:'bg-slate-100 text-slate-700'},
  IN_PROGRESS:{label:'En cours',icon:BookOpen,tone:'bg-[#FFF6DF] text-[#855A00]'},
  COMPLETED:{label:'Terminée',icon:CheckCircle2,tone:'bg-leaf-soft text-leaf-dark'}};

export default function ProgressBadge({status}:{status:ProgressStatus}){
  const {label,icon:Icon,tone}=STATUS[status];
  return(<span className={`inline-flex w-fit items-center gap-2 rounded-full px-3 py-1 text-sm font-semibold ${tone}`}>
    <Icon aria-hidden size={16}/>{label}</span>);
}
