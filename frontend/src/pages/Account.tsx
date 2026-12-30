import {useAuth} from '../auth/AuthContext';
import {ROLES} from '../auth/roles';
import Mascot from '../components/Mascot';

export default function Account(){
  const {user,logout}=useAuth();
  if(!user)return null;
  const rows:[string,string][]=[['Nom complet',user.full_name],
    user.username?['Nom d’utilisateur',user.username]:['Adresse e-mail',user.email??''],
    ['Rôle',ROLES[user.role].label],['État du compte',user.is_active?'Actif':'Désactivé']];
  return(<div className="section bg-navy-soft"><div className="mx-auto max-w-md px-5"><div className="rounded-3xl border-t-8 border-leaf bg-white p-7 shadow-xl">
    {user.role==='CHILD'&&<Mascot mood="cheer" className="mx-auto w-28"/>}
    <h1 className="text-center !text-3xl">Bonjour, {user.full_name}</h1>
    <dl className="mt-6 grid gap-4">{rows.map(([term,value])=><div key={term}><dt className="text-sm text-slate-500">{term}</dt><dd className="break-words font-semibold text-navy-dark">{value}</dd></div>)}</dl>
    <button className="btn mt-7 w-full" onClick={()=>void logout()}>Se déconnecter</button>
  </div></div></div>);
}
