import {useCallback,useEffect,useState} from 'react';
import {Outlet,useLocation} from 'react-router-dom';
import {getTeacherProfile,TeacherProfile} from '../../api/teacher';
import DashboardShell from '../dashboard/DashboardShell';
import {TEACHER_PAGES,teacherPath} from './nav';
import HospitalNotice from './HospitalNotice';

const ITEMS=TEACHER_PAGES.map(page=>({to:teacherPath(page.slug),label:page.label,icon:page.icon}));

export type TeacherContext={profile?:TeacherProfile;failed:boolean;retry:()=>void;setProfile:(profile:TeacherProfile)=>void};

export default function TeacherLayout(){
  const [profile,setProfile]=useState<TeacherProfile>();
  const [failed,setFailed]=useState(false);
  const [version,setVersion]=useState(0);
  const retry=useCallback(()=>setVersion(v=>v+1),[]);
  const {pathname}=useLocation();

  useEffect(()=>{
    const controller=new AbortController();
    setFailed(false);
    getTeacherProfile(controller.signal)
      .then(data=>{if(!controller.signal.aborted)setProfile(data)})
      .catch(()=>{if(!controller.signal.aborted)setFailed(true)});
    return()=>controller.abort();
    // Read again on each page: the hospital may have been deactivated or reactivated.
  },[version,pathname]);

  const subtitle=profile?profile.hospital?.institution_name??'Aucun établissement affecté'
    :failed?'Établissement indisponible':'Chargement…';

  return(<DashboardShell items={ITEMS} label="Espace enseignant" menuLabel="Menu de l’enseignant" fallbackTitle="Espace enseignant"
    subtitle={<p data-testid="hospital-name" className="break-words text-sm font-semibold text-leaf-dark sm:text-base">{subtitle}</p>}>
    {profile&&<HospitalNotice hospital={profile.hospital}/>}
    <Outlet context={{profile,failed,retry,setProfile} satisfies TeacherContext}/>
  </DashboardShell>);
}
