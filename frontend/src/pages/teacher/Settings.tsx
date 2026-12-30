import {useOutletContext} from 'react-router-dom';
import {updateTeacherSettings} from '../../api/teacher';
import {useAuth} from '../../auth/AuthContext';
import type {TeacherContext} from '../../components/teacher/TeacherLayout';
import EditForm,{Field} from '../admin/settings/EditForm';
import ActiveHospitalOnly from './ActiveHospitalOnly';
import {panel} from './ProfileState';

const FIELDS:Field[]=[
  {name:'full_name',label:'Nom complet',max:150,required:true},
  {name:'specialization',label:'Spécialité',max:150}];

export default function Settings(){
  const {refreshUser}=useAuth();
  const {setProfile,retry}=useOutletContext<TeacherContext>();
  return(<ActiveHospitalOnly>{profile=><section aria-labelledby="personal" className={`${panel} mx-auto max-w-2xl`}>
    <h2 id="personal" className="!text-xl">Mes informations personnelles</h2>
    <p className="mb-4 mt-2 text-sm text-slate-500">Votre adresse e-mail, votre rôle, l’état de votre compte et votre établissement sont gérés par l’administrateur.</p>
    <EditForm fields={FIELDS} saved={{full_name:profile.full_name,specialization:profile.specialization??''}} onSave={async v=>{
      try{setProfile(await updateTeacherSettings({full_name:v.full_name,specialization:v.specialization||null}))}
      catch(error){retry();throw error} // the hospital may have just been deactivated
      await refreshUser().catch(()=>{}); // saved already; the header catches up on the next visit
    }}/>
  </section>}</ActiveHospitalOnly>);
}
