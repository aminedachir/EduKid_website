import {Link} from 'react-router-dom';
import {Building2,ChevronRight,GraduationCap,Mail} from 'lucide-react';
import Mascot from '../../components/Mascot';
import {TEACHER_PAGES,teacherPath} from '../../components/teacher/nav';
import {canUseResources} from '../../api/teacher';
import ProfileState from './ProfileState';

export default function Overview(){
  return(<ProfileState>{profile=>{
    const facts=[['Établissement',profile.hospital?.institution_name??'Non affecté',Building2],
      ['Spécialité',profile.specialization??'Non renseignée',GraduationCap],
      ['Adresse e-mail',profile.email,Mail]] as const;
    return(<div className="grid gap-5">
      <section className="flex items-center gap-5 rounded-[2.5rem] bg-navy p-6 text-white md:p-8">
        <div className="min-w-0 flex-1"><h2 className="break-words !text-white">Bienvenue, {profile.full_name}</h2>
          <p className="mt-2 max-w-xl">Votre espace enseignant, pour que l’école continue à l’hôpital.</p></div>
        <div className="hidden w-28 shrink-0 sm:block"><Mascot className="w-full"/></div>
      </section>
      <ul aria-label="Mes informations" className="grid gap-4 lg:grid-cols-3">{facts.map(([label,value,Icon])=>
        <li key={label} className="min-w-0 rounded-3xl border border-navy/10 bg-white p-5">
          <span className="grid h-11 w-11 place-items-center rounded-2xl bg-navy-soft text-navy"><Icon aria-hidden/></span>
          <p className="mt-3 text-sm text-slate-500">{label}</p>
          <p className="font-semibold text-navy-dark [overflow-wrap:anywhere]">{value}</p></li>)}</ul>
      <section aria-labelledby="shortcuts">
        <h2 id="shortcuts" className="!text-2xl">Accès rapides</h2>
        <ul className="mt-3 grid gap-4 lg:grid-cols-3">{TEACHER_PAGES.filter(page=>page.slug&&(page.slug==='profil'||canUseResources(profile))).map(({slug,label,icon:Icon,summary})=><li key={slug}>
          <Link to={teacherPath(slug)} className="group flex h-full items-center gap-4 rounded-3xl border border-navy/10 bg-white p-5 shadow-sm shadow-navy/10">
            <span className="grid h-12 w-12 shrink-0 place-items-center rounded-2xl bg-leaf-soft text-leaf-dark"><Icon aria-hidden/></span>
            <span className="min-w-0 flex-1"><span className="block break-words font-semibold text-navy-dark group-hover:text-leaf">{label}</span>
              <span className="block text-sm">{summary}</span></span>
            <ChevronRight aria-hidden className="shrink-0 text-navy"/></Link></li>)}</ul>
      </section>
    </div>);
  }}</ProfileState>);
}
