import StatusBadge from '../admin/hospitals/StatusBadge';
import {formatDate} from '../admin/hospitals/format';
import ProfileState,{panel} from './ProfileState';
import {teachingLabel} from '../../api/teaching';

export default function Profile(){
  return(<ProfileState>{profile=><div className="mx-auto grid max-w-2xl gap-5">
    <section aria-labelledby="teacher-name" className={panel}>
      <div className="flex flex-wrap items-start justify-between gap-3">
        <h2 id="teacher-name" className="min-w-0 flex-1 break-words !text-2xl">{profile.full_name}</h2><StatusBadge active={profile.is_active}/></div>
      <dl className="mt-5 grid gap-4 sm:grid-cols-2">{[['Nom complet',profile.full_name],['Nom d’utilisateur','Aucun : vous vous connectez avec votre e-mail'],
        ['Adresse e-mail',profile.email],['Spécialité',profile.specialization??'Non renseignée'],
        ['Établissement',profile.hospital?.institution_name??'Non affecté'],
        ['Enseignement',teachingLabel(profile)],
        ['État de l’établissement',profile.hospital?profile.hospital.is_active?'Actif':'Désactivé':'Non affecté'],
        ['État du compte',profile.is_active?'Actif':'Désactivé'],['Compte créé le',formatDate(profile.created_at)]].map(([term,value])=>
        <div key={term} className="min-w-0"><dt className="text-sm text-slate-500">{term}</dt><dd className="font-semibold text-navy-dark [overflow-wrap:anywhere]">{value}</dd></div>)}</dl>
      <p className="mt-5 text-sm text-slate-500">Votre nom et votre spécialité se modifient dans « Paramètres ». Le reste est géré par l’administrateur.</p>
    </section>
  </div>}</ProfileState>);
}
