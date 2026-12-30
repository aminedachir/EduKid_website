import {useEffect,useState} from 'react';
import {RefreshCw} from 'lucide-react';
import axios from 'axios';
import {errorCode} from '../../admin/hospitals/errors';

export const panel='rounded-3xl border border-navy/10 bg-white';
export const select='min-h-[2.75rem] min-w-0 rounded-full border border-navy/20 bg-white px-4';
const amber='inline-block rounded-full bg-[#FFF6DF] px-3 py-1 text-sm font-semibold text-[#855A00]';

export const Unassigned=()=><span className={`${amber} whitespace-nowrap`}>Non affecté</span>;
export const InactiveTeacher=()=><span className={amber}>Enseignant inactif</span>;

const MESSAGES:Record<string,string>={
  group_name_taken:'Un groupe de votre établissement porte déjà ce nom.',
  invalid_teacher:'Cet enseignant n’est plus disponible. Choisissez un enseignant actif.',
  teacher_inactive:'L’enseignant de ce groupe est inactif. Affectez d’abord un enseignant actif au groupe.',
  level_mismatch:'L’enfant et le groupe n’ont pas le même niveau scolaire.',
  group_not_empty:'Ce groupe contient des enfants. Retirez-les ou déplacez-les d’abord.'};

export function groupError(error:unknown){
  const status=axios.isAxiosError(error)?error.response?.status:undefined;
  if(!status)return 'Serveur injoignable. Vérifiez la connexion, puis réessayez.';
  if(status===404)return 'Cet élément n’existe plus. Rechargez la page.';
  return MESSAGES[errorCode(error)??'']??(status===400?'Le serveur a refusé ces informations. Vérifiez les champs.'
    :status===409?'Les informations ont changé entre-temps. Rechargez la page.':'Action impossible pour le moment. Réessayez.');
}

/** Loads data again when key changes or after reload(). The last data stays while reloading. */
export function useLoad<T>(load:(signal:AbortSignal)=>Promise<T>,key:string){
  const [state,setState]=useState<{data?:T;failure?:'missing'|'error';error?:unknown;loading:boolean}>({loading:true});
  const [version,setVersion]=useState(0);
  useEffect(()=>{
    const controller=new AbortController();
    setState(current=>({data:current.data,loading:true}));
    load(controller.signal)
      .then(data=>{if(!controller.signal.aborted)setState({data,loading:false})})
      .catch(error=>{if(!controller.signal.aborted)
        setState({error,failure:axios.isAxiosError(error)&&error.response?.status===404?'missing':'error',loading:false})});
    return()=>controller.abort();
  },[key,version]);
  return {...state,reload:()=>setVersion(n=>n+1)};
}

export function LoadFailed({text,retry}:{text:string;retry:()=>void}){
  return(<div className={`${panel} p-8 text-center`}><p role="alert">{text}</p>
    <button type="button" className="btn mt-5 gap-2" onClick={retry}><RefreshCw aria-hidden size={18}/>Réessayer</button></div>);
}
