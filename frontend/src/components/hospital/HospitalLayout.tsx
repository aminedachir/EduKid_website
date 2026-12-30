import {useCallback,useEffect,useState} from 'react';
import {Outlet} from 'react-router-dom';
import {getHospitalProfile} from '../../api/hospital';
import DashboardShell from '../dashboard/DashboardShell';
import {HOSPITAL_PAGES,hospitalPath} from './nav';

const ITEMS=HOSPITAL_PAGES.map(page=>({to:hospitalPath(page.slug),label:page.label,icon:page.icon}));

export type HospitalContext={name?:string;failed:boolean;retry:()=>void};

export default function HospitalLayout(){
  const [name,setName]=useState<string>();
  const [failed,setFailed]=useState(false);
  const [version,setVersion]=useState(0);
  const retry=useCallback(()=>setVersion(v=>v+1),[]);

  useEffect(()=>{
    const controller=new AbortController();
    setFailed(false);
    getHospitalProfile(controller.signal)
      .then(data=>{if(!controller.signal.aborted)setName(data.institution_name)})
      .catch(()=>{if(!controller.signal.aborted)setFailed(true)});
    return()=>controller.abort();
  },[version]);

  return(<DashboardShell items={ITEMS} label="Espace hôpital" menuLabel="Menu de l’hôpital" fallbackTitle="Espace hôpital"
    subtitle={<p data-testid="hospital-name" className="break-words text-sm font-semibold text-leaf-dark sm:text-base">
      {name??(failed?'Établissement indisponible':'Chargement…')}</p>}>
    <Outlet context={{name,failed,retry} satisfies HospitalContext}/>
  </DashboardShell>);
}
