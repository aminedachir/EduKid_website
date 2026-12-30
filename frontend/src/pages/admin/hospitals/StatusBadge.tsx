export default function StatusBadge({active}:{active:boolean}){
  return(<span className={`inline-flex items-center gap-1.5 whitespace-nowrap rounded-full px-3 py-1 text-sm font-semibold ${active?'bg-leaf-soft text-leaf-dark':'bg-slate-100 text-slate-600'}`}>
    <span aria-hidden className={`h-2 w-2 rounded-full ${active?'bg-leaf':'bg-slate-400'}`}/>{active?'Actif':'Inactif'}</span>);
}
