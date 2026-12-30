import type {TeacherProfile} from '../../api/teacher';

/** Shown on every teacher page while resources are blocked. */
export default function HospitalNotice({hospital}:{hospital:TeacherProfile['hospital']}){
  if(hospital?.is_active)return null;
  return(<div className="mb-5 rounded-3xl border border-[#E8C66A] bg-[#FFF6DF] p-5 text-[#855A00]">
    <h2 className="!text-lg !text-[#855A00]">{hospital?'Établissement désactivé':'Aucun établissement affecté'}</h2>
    <p className="mt-1">{hospital?'Le compte de votre établissement est désactivé.':'Votre compte n’est rattaché à aucun hôpital.'}{' '}
      Les ressources pédagogiques et les activités sont bloquées : seul votre profil reste consultable. Contactez l’administrateur.</p>
  </div>);
}
