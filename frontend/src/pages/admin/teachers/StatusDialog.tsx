import {useState} from 'react';
import {setTeacherStatus,Teacher} from '../../../api/teachers';
import Modal,{secondaryButton} from '../../../components/admin/Modal';
import {errorMessage} from './errors';

export default function StatusDialog({teacher,onClose,onDone}:{teacher:Teacher;onClose:()=>void;onDone:(saved:Teacher)=>void}){
  const activate=!teacher.user.is_active;
  const [busy,setBusy]=useState(false);
  const [failure,setFailure]=useState('');
  async function confirm(){
    setBusy(true);setFailure('');
    try{onDone(await setTeacherStatus(teacher.id,activate))}
    catch(error){setFailure(errorMessage(error));setBusy(false)}
  }
  return(<Modal title={activate?'Activer ce compte ?':'Désactiver ce compte ?'} onClose={onClose} busy={busy}>
    <p className="mt-4 break-words font-semibold text-navy-dark">{teacher.user.full_name}</p>
    {activate?<p className="mt-2">Ce compte pourra de nouveau se connecter à EduKid.</p>:<>
      <p className="mt-2">Ce compte ne pourra plus se connecter, et ses sessions ouvertes seront bloquées.</p>
      <p className="mt-2">Rien n’est supprimé. Vous pourrez réactiver le compte à tout moment.</p></>}
    {failure&&<p role="alert" className="mt-4 text-red-700">{failure}</p>}
    <div className="mt-6 flex flex-col-reverse gap-3 sm:flex-row sm:justify-end">
      <button type="button" className={secondaryButton} disabled={busy} onClick={onClose}>Annuler</button>
      <button type="button" disabled={busy} onClick={confirm}
        className={activate?'btn justify-center disabled:opacity-60':'inline-flex min-h-[2.75rem] items-center justify-center rounded-full bg-red-700 px-6 font-semibold text-white hover:bg-red-800 disabled:opacity-60'}>
        {busy?'Veuillez patienter…':activate?'Activer le compte':'Désactiver le compte'}</button>
    </div>
  </Modal>);
}
