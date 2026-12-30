import type {ReactNode} from 'react';
import {Link} from 'react-router-dom';
import {Lock} from 'lucide-react';
import {canUseResources,TeacherProfile} from '../../api/teacher';
import {teacherPath} from '../../components/teacher/nav';
import ProfileState,{panel} from './ProfileState';

/** Wrap every teacher page except the overview and the profile in this. */
export default function ActiveHospitalOnly({children}:{children:ReactNode|((profile:TeacherProfile)=>ReactNode)}){
  return(<ProfileState>{profile=>canUseResources(profile)
    ?<>{typeof children==='function'?children(profile):children}</>
    :<section aria-labelledby="locked" className={`${panel} py-12 text-center`}>
      <Lock aria-hidden size={36} className="mx-auto text-slate-400"/>
      <h2 id="locked" className="mt-3 !text-2xl">Accès bloqué</h2>
      <p className="mx-auto mt-2 max-w-md">Cette page sera accessible lorsque votre compte sera rattaché à un établissement actif.</p>
      <Link to={teacherPath('profil')} className="btn mt-6">Voir mon profil</Link>
    </section>}</ProfileState>);
}
