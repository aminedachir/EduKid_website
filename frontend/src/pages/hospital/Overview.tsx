import {Link,useOutletContext} from 'react-router-dom';
import {ChevronRight} from 'lucide-react';
import {useAuth} from '../../auth/AuthContext';
import Mascot from '../../components/Mascot';
import type {HospitalContext} from '../../components/hospital/HospitalLayout';
import {HOSPITAL_PAGES,hospitalPath} from '../../components/hospital/nav';
import Statistics from './Statistics';

export default function Overview(){
  const {user}=useAuth();
  const {name,failed,retry}=useOutletContext<HospitalContext>();
  if(!user)return null;
  return(<div className="grid gap-5">
    <section className="flex items-center gap-5 rounded-[2.5rem] bg-navy p-6 text-white md:p-8">
      <div className="min-w-0 flex-1"><h2 className="break-words !text-white">Bienvenue, {user.full_name}</h2>
        {name&&<p className="mt-2 break-words text-lg font-semibold">{name}</p>}
        <p className="mt-2 max-w-xl">Ce tableau de bord résume les comptes des enfants inscrits par votre établissement, pour que l’école continue à l’hôpital.</p></div>
      <div className="hidden w-28 shrink-0 sm:block"><Mascot className="w-full"/></div>
    </section>

    {failed&&<div role="alert" className="rounded-3xl border border-red-200 bg-white p-5">
      <p className="text-red-700">Impossible de charger les informations de votre établissement.</p>
      <button type="button" className="btn mt-3" onClick={retry}>Réessayer</button></div>}

    <Statistics/>

    <section aria-labelledby="shortcuts">
      <h2 id="shortcuts" className="!text-2xl">Accès rapides</h2>
      <ul className="mt-3 grid gap-4 lg:grid-cols-2">{HOSPITAL_PAGES.filter(page=>page.slug).map(({slug,label,icon:Icon,summary})=><li key={slug}>
        <Link to={hospitalPath(slug)} className="group flex h-full items-center gap-4 rounded-3xl border border-navy/10 bg-white p-5 shadow-sm shadow-navy/10">
          <span className="grid h-12 w-12 shrink-0 place-items-center rounded-2xl bg-leaf-soft text-leaf-dark"><Icon aria-hidden/></span>
          <span className="min-w-0 flex-1"><span className="block break-words font-semibold text-navy-dark group-hover:text-leaf">{label}</span>
            <span className="block text-sm">{summary}</span></span>
          <ChevronRight aria-hidden className="shrink-0 text-navy"/></Link></li>)}</ul>
    </section>
  </div>);
}
