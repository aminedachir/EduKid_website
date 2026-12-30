import {Link} from 'react-router-dom';
import {ChevronRight} from 'lucide-react';
import {useAuth} from '../../auth/AuthContext';
import {ADMIN_PAGES,adminPath} from '../../components/admin/nav';
import Statistics from '../../components/admin/Statistics';
import Mascot from '../../components/Mascot';

const panel='rounded-3xl border border-navy/10 bg-white p-6';
const AREAS=ADMIN_PAGES.filter(page=>['hopitaux','enseignants','enfants','utilisateurs'].includes(page.slug));

export default function Overview(){
  const {user}=useAuth();
  if(!user)return null;
  return(<div className="grid gap-5 xl:grid-cols-3">
    <section className="flex items-center gap-5 rounded-[2.5rem] bg-navy p-6 text-white md:p-8 xl:col-span-3">
      <div className="min-w-0 flex-1"><h2 className="break-words !text-white">Bonjour, {user.full_name}</h2>
        <p className="mt-2 max-w-xl">Votre espace pour administrer EduKid. D’autres outils de gestion arriveront dans les prochaines phases.</p></div>
      <div className="hidden w-28 shrink-0 sm:block"><Mascot className="w-full"/></div>
    </section>

    <div className="xl:col-span-3"><Statistics/></div>

    <section aria-labelledby="areas" className={`${panel} xl:col-span-2`}>
      <h2 id="areas" className="!text-2xl">Gestion</h2>
      <ul className="mt-3 divide-y divide-navy/10">{AREAS.map(({slug,label,icon:Icon,summary})=><li key={slug}>
        <Link to={adminPath(slug)} className="group flex items-center gap-4 rounded-xl py-4">
          <span className="grid h-12 w-12 shrink-0 place-items-center rounded-2xl bg-leaf-soft text-leaf-dark"><Icon aria-hidden/></span>
          <span className="min-w-0 flex-1"><span className="block font-semibold text-navy-dark group-hover:text-leaf">{label}</span>
            <span className="block text-sm">{summary}</span></span>
          <ChevronRight aria-hidden className="shrink-0 text-navy"/></Link></li>)}</ul>
    </section>

    <div className="grid content-start gap-5">
      <section aria-labelledby="account" className={panel}>
        <h2 id="account" className="!text-2xl">Votre compte</h2>
        <dl className="mt-4 grid gap-3">
          <div><dt className="text-sm text-slate-500">Adresse e-mail</dt><dd className="break-words font-semibold text-navy-dark">{user.email}</dd></div>
          <div><dt className="text-sm text-slate-500">État du compte</dt><dd className="font-semibold text-navy-dark">{user.is_active?'Actif':'Désactivé'}</dd></div>
        </dl>
      </section>
    </div>
  </div>);
}
