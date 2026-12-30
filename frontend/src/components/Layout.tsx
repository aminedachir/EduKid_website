import {useState} from 'react';
import {Link,NavLink} from 'react-router-dom';
import {Menu,X} from 'lucide-react';
import {useAuth} from '../auth/AuthContext';
import {ROLES} from '../auth/roles';
const links=[['/','Accueil'],['/a-propos','À propos'],['/contact','Contact']];
export const Brand=({to='/'}:{to?:string})=>(<Link to={to} className="flex items-center gap-2 font-display text-2xl font-extrabold text-navy"><img src="/mark.png" alt="" className="h-12"/><span>Edu<span className="text-leaf">Kid</span></span></Link>);
export function Navbar(){
  const [open,setOpen]=useState(false);
  const {status,user,logout}=useAuth();
  // Children get a shorter menu: their lessons and the way out.
  const child=user?.role==='CHILD';
  const current=child?'font-semibold text-leaf-dark underline underline-offset-8':'font-semibold text-leaf';
  const item=child?'flex min-h-[2.75rem] items-center ':'';
  return(<header className={`sticky top-0 z-20 px-3 pt-3 ${child?'child-space':''}`}>
    <nav className="mx-auto flex max-w-6xl flex-wrap items-center justify-between rounded-[2rem] border border-navy/10 bg-white/85 px-5 py-2 shadow-xl shadow-navy/10 backdrop-blur-lg">
      <Brand to={child?ROLES.CHILD.path:'/'}/>
      <button className="grid h-11 w-11 place-items-center rounded-full text-navy md:hidden" aria-label="Menu" aria-expanded={open} onClick={()=>setOpen(!open)}>{open?<X/>:<Menu/>}</button>
      <div className={`${open?'flex':'hidden'} w-full flex-col gap-4 py-3 md:flex md:w-auto md:flex-row md:items-center md:gap-8 md:py-0`}>
        {!child&&links.map(([to,label])=><NavLink key={to} to={to} onClick={()=>setOpen(false)} className={({isActive})=>isActive?'font-semibold text-leaf':'text-navy'}>{label}</NavLink>)}
        {user?<>
          <NavLink to={ROLES[user.role].path} onClick={()=>setOpen(false)} className={({isActive})=>item+(isActive?current:'text-navy')}>{ROLES[user.role].nav}</NavLink>
          <button type="button" onClick={()=>{setOpen(false);void logout()}} className="btn">Se déconnecter</button>
        </>:status!=='loading'&&<Link to="/connexion" onClick={()=>setOpen(false)} className="btn">Se connecter</Link>}
      </div>
    </nav></header>);
}
export function Footer(){
  const child=useAuth().user?.role==='CHILD';
  const home=child?ROLES.CHILD.path:'/';
  return(<footer className="rounded-t-[3rem] bg-navy-dark pb-10 pt-14 text-white [&_a]:text-white [&_span]:text-white">
  <div className="wrap flex flex-col gap-6 md:flex-row md:justify-between">
    <div><div className="inline-block rounded-2xl bg-white px-4 py-2 [&_a]:!text-navy [&_span_span]:!text-leaf [&_a>span]:!text-navy"><Brand to={home}/></div><p className="mt-2 max-w-sm">L’école continue, même à l’hôpital.</p><p lang="ar" dir="rtl" className="mt-1">التعليم التفاعلي والممتع للأطفال في المستشفيات</p></div>
    {!child&&<div className="flex flex-col gap-2 text-navy">{[...links,['/connexion','Se connecter']].map(([to,l])=><Link key={to} to={to}>{l}</Link>)}</div>}
  </div><p className="wrap mt-6 text-sm">© {new Date().getFullYear()} EduKid, Algérie</p></footer>);
}
