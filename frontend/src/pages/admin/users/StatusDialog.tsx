import {useState} from 'react';
import {Account,setUserStatus} from '../../../api/users';
import Modal,{secondaryButton} from '../../../components/admin/Modal';
import {errorMessage} from './errors';

export default function StatusDialog({account,onClose,onDone}:{account:Account;onClose:()=>void;onDone:(saved:Account)=>void}){
  const activate=!account.is_active;
  const [busy,setBusy]=useState(false);
  const [failure,setFailure]=useState('');
  async function confirm(){
    setBusy(true);setFailure('');
    try{onDone(await setUserStatus(account.id,activate))}
    catch(error){setFailure(errorMessage(error));setBusy(false)}
  }
  return(<Modal title={activate?'Activer ce compte ?':'Désactiver ce compte ?'} onClose={onClose} busy={busy}>
    <p className="mt-4 break-words font-semibold text-navy-dark">{account.full_name}</p>
    {activate?<p className="mt-2">Ce compte pourra de nouveau se connecter à EduKid.</p>:<>
      <p className="mt-2">Ce compte ne pourra plus se connecter, et ses sessions ouvertes seront bloquées.</p>
      {account.role==='HOSPITAL'&&<p className="mt-2">Cet hôpital ne pourra plus gérer ses enfants. Les comptes des enfants ne changent pas : ils peuvent toujours se connecter.</p>}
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
