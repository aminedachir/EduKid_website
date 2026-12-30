import {useState} from 'react';
import {setSubjectStatus,Subject} from '../../../api/subjects';
import Modal,{secondaryButton} from '../../../components/admin/Modal';
import {errorMessage} from './errors';

export default function StatusDialog({subject,onClose,onDone}:{subject:Subject;onClose:()=>void;onDone:(saved:Subject)=>void}){
  const activate=!subject.is_active;
  const [busy,setBusy]=useState(false);
  const [failure,setFailure]=useState('');
  async function confirm(){
    setBusy(true);setFailure('');
    try{onDone(await setSubjectStatus(subject.id,activate))}
    catch(error){setFailure(errorMessage(error));setBusy(false)}
  }
  return(<Modal title={activate?'Activer cette matière ?':'Désactiver cette matière ?'} onClose={onClose} busy={busy}>
    <p className="mt-4 break-words font-semibold text-navy-dark">{subject.name}</p>
    <p className="mt-2">{activate?'La matière sera de nouveau marquée comme active.'
      :'La matière sera marquée comme inactive. Rien n’est supprimé : vous pourrez la réactiver à tout moment.'}</p>
    {failure&&<p role="alert" className="mt-4 text-red-700">{failure}</p>}
    <div className="mt-6 flex flex-col-reverse gap-3 sm:flex-row sm:justify-end">
      <button type="button" className={secondaryButton} disabled={busy} onClick={onClose}>Annuler</button>
      <button type="button" disabled={busy} onClick={confirm}
        className={activate?'btn justify-center disabled:opacity-60':'inline-flex min-h-[2.75rem] items-center justify-center rounded-full bg-red-700 px-6 font-semibold text-white hover:bg-red-800 disabled:opacity-60'}>
        {busy?'Veuillez patienter…':activate?'Activer la matière':'Désactiver la matière'}</button>
    </div>
  </Modal>);
}
