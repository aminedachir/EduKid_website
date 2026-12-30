import {ReactNode,useEffect,useRef} from 'react';
import {Link,useLocation} from 'react-router-dom';
import {Menu,X} from 'lucide-react';
import {useAuth} from '../../auth/AuthContext';
import {ROLES} from '../../auth/roles';
import {Brand} from '../Layout';
import SideNav,{NavItem} from '../admin/SideNav';

const initials=(name:string)=>name.trim().split(/\s+/).slice(0,2).map(word=>[...word][0]).join('').toUpperCase();
const brandBox='rounded-2xl bg-white px-3 py-1';

type Props={items:NavItem[];label:string;menuLabel:string;fallbackTitle:string;className?:string;
  subtitle?:ReactNode;actions?:ReactNode;children:ReactNode};

/** Sidebar, phone drawer and header shared by the dashboards. items[0] is the home page. */
export default function DashboardShell({items,label,menuLabel,fallbackTitle,className='',subtitle,actions,children}:Props){
  const {user}=useAuth();
  const {pathname}=useLocation();
  const drawer=useRef<HTMLDialogElement>(null);
  const path=pathname.replace(/\/+$/,'');
  const title=items.find((item,index)=>item.to===path||(index>0&&path.startsWith(`${item.to}/`)))?.label??fallbackTitle;
  const close=()=>drawer.current?.close();

  useEffect(()=>{close()},[pathname]);
  useEffect(()=>{const before=document.title;document.title=`${title} — EduKid`;return()=>{document.title=before}},[title]);
  useEffect(()=>{ // the drawer is for phones only: close it if the screen grows
    const wide=window.matchMedia('(min-width: 768px)');
    const sync=()=>{if(wide.matches)close()};
    wide.addEventListener('change',sync);
    return()=>wide.removeEventListener('change',sync);
  },[]);

  if(!user)return null;
  return(<div className={`${className}min-h-screen bg-navy-soft/60 md:grid md:grid-cols-[6.5rem_minmax(0,1fr)] lg:grid-cols-[17rem_minmax(0,1fr)]`}>
    <aside className="sticky top-0 hidden h-screen flex-col gap-5 overflow-y-auto bg-navy-dark p-2 md:flex lg:p-4">
      <div className={`${brandBox} hidden lg:block`}><Brand/></div>
      <Link to={items[0].to} aria-label={items[0].label} className="mx-auto rounded-2xl bg-white p-2 lg:hidden"><img src="/mark.png" alt="" className="h-10"/></Link>
      <SideNav items={items} label={label} compact/>
    </aside>

    <dialog ref={drawer} aria-label={menuLabel} onClick={e=>{if(e.target===drawer.current)close()}}
      className="m-0 h-full max-h-none w-72 max-w-[85vw] bg-navy-dark p-0 backdrop:bg-navy-dark/50">
      <div className="flex min-h-full flex-col gap-5 p-4">
        <div className="flex items-center justify-between gap-2"><div className={brandBox}><Brand/></div>
          <button type="button" aria-label="Fermer le menu" onClick={close} className="p-2 text-white focus-visible:!outline-white"><X aria-hidden/></button></div>
        <SideNav items={items} label={label} onNavigate={close}/>
      </div>
    </dialog>

    <div className="min-w-0">
      <header className="sticky top-0 z-20 flex items-center gap-2 border-b border-navy/10 bg-white/90 px-3 py-3 sm:gap-3 sm:px-4 backdrop-blur-lg lg:px-8">
        <button type="button" aria-label="Ouvrir le menu" aria-haspopup="dialog" onClick={()=>drawer.current?.showModal()} className="p-2 text-navy md:hidden"><Menu aria-hidden/></button>
        <div className="min-w-0 flex-1"><h1 className="break-words !text-lg sm:!text-2xl md:!text-3xl">{title}</h1>{subtitle}</div>
        {actions}
        <div className="flex items-center gap-3">
          <span aria-hidden className="grid h-11 w-11 shrink-0 place-items-center rounded-full bg-navy font-display font-extrabold text-white">{initials(user.full_name)}</span>
          <div className="sr-only leading-tight sm:not-sr-only">
            <p className="max-w-[12rem] truncate font-semibold text-navy-dark">{user.full_name}</p>
            <p className="text-sm text-slate-500">{ROLES[user.role].label}</p>
          </div>
        </div>
      </header>
      <main className="mx-auto max-w-6xl p-4 md:p-6 lg:p-8">{children}</main>
    </div>
  </div>);
}
