import {FormEvent,useState} from 'react';
import {Navigate} from 'react-router-dom';
import axios from 'axios';
import {Eye,EyeOff} from 'lucide-react';
import {useAuth} from '../auth/AuthContext';
import {ROLES} from '../auth/roles';
import Mascot from '../components/Mascot';

function message(error:unknown){
  const status=axios.isAxiosError(error)?error.response?.status:undefined;
  if(status===401)return 'Identifiant ou mot de passe incorrect.';
  if(status===400)return 'Vérifiez l’identifiant et le mot de passe.';
  return 'Connexion impossible pour le moment. Réessayez.';
}
export default function Login(){
  const {user,login}=useAuth();
  const [show,setShow]=useState(false),[identifier,setIdentifier]=useState(''),[password,setPassword]=useState('');
  const [error,setError]=useState(''),[busy,setBusy]=useState(false);
  if(user)return <Navigate to={ROLES[user.role].path} replace/>;
  async function submit(event:FormEvent){
    event.preventDefault();setError('');setBusy(true);
    try{await login(identifier,password)}
    catch(failure){setError(message(failure));setBusy(false)}
  }
  return(<div className="section bg-navy-soft"><div className="mx-auto max-w-md px-5"><div className="rounded-3xl border-t-8 border-leaf bg-white p-7 shadow-xl">
  <Mascot className="mx-auto w-28"/><h1 className="text-center !text-3xl">Bon retour !</h1>
  <form className="mt-6 grid gap-4" onSubmit={submit}>
    <label>Identifiant<input required autoComplete="username" autoCapitalize="none" spellCheck={false} value={identifier} onChange={e=>setIdentifier(e.target.value)} className="field"/>
    <span className="mt-1 block text-sm text-slate-500">Élève : nom d’utilisateur. Adulte : adresse e-mail.</span></label>
    <label>Mot de passe<span className="relative block"><input required type={show?'text':'password'} autoComplete="current-password" value={password} onChange={e=>setPassword(e.target.value)} className="field pr-12"/>
    <button type="button" aria-label={show?'Masquer le mot de passe':'Afficher le mot de passe'} onClick={()=>setShow(!show)} className="absolute right-3 top-4 text-navy">{show?<EyeOff/>:<Eye/>}</button></span></label>
    <button className="btn disabled:opacity-60" disabled={busy}>{busy?'Connexion…':'Se connecter'}</button>
    {error&&<p role="alert" className="text-center text-red-700">{error}</p>}
  </form></div></div></div>);
}
