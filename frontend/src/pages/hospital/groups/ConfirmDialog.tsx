import {ReactNode,useState} from 'react';
import Modal,{secondaryButton} from '../../../components/admin/Modal';
import {groupError} from './shared';

export default function ConfirmDialog({title,children,action,run,onDone,onClose}:{title:string;children:ReactNode;
  action:string;run:()=>Promise<unknown>;onDone:()=>void;onClose:()=>void}){
  const [busy,setBusy]=useState(false);
  const [failure,setFailure]=useState('');
  async function confirm(){
    setBusy(true);setFailure('');
    try{await run();onDone()}
    catch(error){setFailure(groupError(error));setBusy(false)}
  }
  return(<Modal title={title} onClose={onClose} busy={busy}>
    <div className="mt-4 break-words">{children}</div>
    {failure&&<p role="alert" className="mt-4 text-red-700">{failure}</p>}
    <div className="mt-6 flex flex-col-reverse gap-3 sm:flex-row sm:justify-end">
      <button type="button" className={secondaryButton} disabled={busy} onClick={onClose}>Annuler</button>
      <button type="button" disabled={busy} onClick={confirm}
        className="inline-flex min-h-[2.75rem] items-center justify-center rounded-full bg-red-700 px-6 font-semibold text-white hover:bg-red-800 disabled:opacity-60">
        {busy?'Veuillez patienter…':action}</button>
    </div>
  </Modal>);
}
