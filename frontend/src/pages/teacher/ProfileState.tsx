import type {ReactNode} from 'react';
import {useOutletContext} from 'react-router-dom';
import {RefreshCw} from 'lucide-react';
import type {TeacherProfile} from '../../api/teacher';
import type {TeacherContext} from '../../components/teacher/TeacherLayout';

export const panel='rounded-3xl border border-navy/10 bg-white p-6';

/** Loading and error states shared by the pages that need the teacher's profile. */
export default function ProfileState({children}:{children:(profile:TeacherProfile)=>ReactNode}){
  const {profile,failed,retry}=useOutletContext<TeacherContext>();
  if(failed)return(<div className={`${panel} text-center`}><p role="alert">Impossible de charger vos informations.</p>
    <button type="button" className="btn mt-5 gap-2" onClick={retry}><RefreshCw aria-hidden size={18}/>Réessayer</button></div>);
  if(!profile)return <p role="status" className={`${panel} animate-pulse`}>Chargement de vos informations…</p>;
  return <>{children(profile)}</>;
}
