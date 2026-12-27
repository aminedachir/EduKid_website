import {useState} from 'react';
import {Eye,EyeOff} from 'lucide-react';
import Mascot from '../components/Mascot';
export default function Login(){
  const [show,setShow]=useState(false),[done,setDone]=useState(false);
  return(<div className="section bg-navy-soft"><div className="mx-auto max-w-md px-5"><div className="rounded-3xl border-t-8 border-leaf bg-white p-7 shadow-xl">
  <Mascot className="mx-auto w-28"/><h1 className="text-center !text-3xl">Bon retour !</h1>
  <form className="mt-6 grid gap-4" onSubmit={e=>{e.preventDefault();setDone(true)}}>
    <label>Identifiant<input required autoComplete="username" className="field"/></label>
    <label>Mot de passe<span className="relative block"><input required type={show?'text':'password'} autoComplete="current-password" className="field pr-12"/>
    <button type="button" aria-label={show?'Masquer le mot de passe':'Afficher le mot de passe'} onClick={()=>setShow(!show)} className="absolute right-3 top-4 text-navy">{show?<EyeOff/>:<Eye/>}</button></span></label>
    <button className="btn">Se connecter</button>
    {done&&<p role="status" className="text-center">La connexion aux comptes n’est pas encore ouverte.</p>}
  </form></div></div></div>);
}
