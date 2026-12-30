import {useState} from 'react';
import {Hospital,setHospitalStatus} from '../../../api/hospitals';
import Modal,{secondaryButton} from '../../../components/admin/Modal';
import {errorMessage} from './errors';

export default function StatusDialog({hospital,onClose,onDone}:{hospital:Hospital;onClose:()=>void;onDone:(saved:Hospital)=>void}){
  const activate=!hospital.user.is_active;
  const [busy,setBusy]=useState(false);
  const [failure,setFailure]=useState('');
  async function confirm(){
    setBusy(true);setFailure('');
    try{onDone(await setHospitalStatus(hospital.id,activate))}
    catch(error){setFailure(errorMessage(error));setBusy(false)}
  }
  return(<Modal title={activate?'Activer ce compte ?':'Désactiver ce compte ?'} onClose={onClose} busy={busy}>
    <p className="mt-4 break-words font-semibold text-navy-dark">{hospital.institution_name}</p>
    {activate?<p className="mt-2">L’hôpital pourra de nouveau se connecter et gérer ses enfants.</p>:<>
      <p className="mt-2">L’hôpital ne pourra plus se connecter ni gérer ses enfants, et ses sessions ouvertes seront bloquées.</p>
      <p className="mt-2">Rien n’est supprimé : les enfants inscrits et leurs données sont conservés, et ils peuvent toujours se connecter. Vous pourrez réactiver le compte à tout moment.</p></>}
    {failure&&<p role="alert" className="mt-4 text-red-700">{failure}</p>}
    <div className="mt-6 flex flex-col-reverse gap-3 sm:flex-row sm:justify-end">
      <button type="button" className={secondaryButton} disabled={busy} onClick={onClose}>Annuler</button>
      <button type="button" disabled={busy} onClick={confirm}
        className={activate?'btn justify-center disabled:opacity-60':'inline-flex min-h-[2.75rem] items-center justify-center rounded-full bg-red-700 px-6 font-semibold text-white hover:bg-red-800 disabled:opacity-60'}>
        {busy?'Veuillez patienter…':activate?'Activer le compte':'Désactiver le compte'}</button>
    </div>
  </Modal>);
}
