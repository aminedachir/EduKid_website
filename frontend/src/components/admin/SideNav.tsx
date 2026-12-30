import {NavLink} from 'react-router-dom';
import {LogOut,LucideIcon} from 'lucide-react';
import {useAuth} from '../../auth/AuthContext';

export type NavItem={to:string;label:string;icon:LucideIcon};

// compact: icon above a small label (tablet rail). Otherwise icon beside the label.
export default function SideNav({items,label:navLabel,compact=false,onNavigate}:{items:NavItem[];label:string;compact?:boolean;onNavigate?:()=>void}){
  const {logout}=useAuth();
  const item=`flex rounded-2xl font-semibold transition-colors focus-visible:!outline-white ${compact
    ?'flex-col items-center gap-1 px-1 py-2 text-center text-[0.68rem] leading-tight lg:flex-row lg:gap-3 lg:px-4 lg:py-3 lg:text-left lg:text-base'
    :'items-center gap-3 px-4 py-3'}`;
  return(<nav aria-label={navLabel} className="flex flex-1 flex-col">
    <ul className="grid gap-1">{items.map(({to,label,icon:Icon})=><li key={to}>
      <NavLink to={to} end={to===items[0].to} onClick={onNavigate} className={({isActive})=>`${item} ${isActive?'bg-white text-navy-dark':'text-white/85 hover:bg-white/10'}`}>
        <Icon aria-hidden size={20} className="shrink-0"/><span className="max-w-full break-words">{label}</span></NavLink></li>)}</ul>
    <button type="button" data-logout onClick={()=>{onNavigate?.();void logout()}} className={`${item} mt-auto text-white/85 hover:bg-white/10`}>
      <LogOut aria-hidden size={20} className="shrink-0"/><span>Se déconnecter</span></button>
  </nav>);
}
