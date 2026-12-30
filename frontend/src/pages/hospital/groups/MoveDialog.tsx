import {useState} from 'react';
import {assignChild,listAllGroups} from '../../../api/groups';
import type {OwnChild} from '../../../api/hospital';
import {levelCode} from '../../../api/children';
import Modal,{secondaryButton} from '../../../components/admin/Modal';
import {groupError,useLoad} from './shared';

/** Puts a child in a group of the same level, or moves it to another one. */
export default function MoveDialog({child,onClose,onDone}:{child:OwnChild;onClose:()=>void;onDone:(saved:OwnChild)=>void}){
  const level=levelCode(child.school_cycle,child.school_grade);
  const groups=useLoad(signal=>listAllGroups(level,signal),level);
  const [target,setTarget]=useState('');
  const [busy,setBusy]=useState(false);
  const [failure,setFailure]=useState('');
  const options=groups.data?.filter(group=>group.id!==child.group?.id);
  const open=options?.some(group=>group.teacher.is_active);

  async function submit(){
    setBusy(true);setFailure('');
    try{onDone(await assignChild(child.id,Number(target)))}
    catch(error){setFailure(groupError(error));setBusy(false);setTarget('');groups.reload()}
  }

  return(<Modal title={child.group?'Changer de groupe':'Affecter à un groupe'} onClose={onClose} busy={busy}>
    <p className="mt-4 break-words font-semibold text-navy-dark">{child.user.full_name} ({level})</p>
    <p className="mt-1 text-sm">{child.group?`Groupe actuel : ${child.group.name}`:'Actuellement : Non affecté'}</p>
    <label htmlFor="move-group" className="mt-4 block font-semibold text-navy-dark">Nouveau groupe</label>
    <select id="move-group" className="field bg-white" disabled={!options||busy} value={target} onChange={e=>setTarget(e.target.value)}>
      <option value="">{options?'Choisir un groupe…':groups.failure?'Liste indisponible':'Chargement…'}</option>
      {options?.map(group=><option key={group.id} value={group.id} disabled={!group.teacher.is_active}>
        {group.name} — {group.teacher.full_name}{group.teacher.is_active?'':' (inactif)'}</option>)}</select>
    {options&&!open&&<p className="mt-2 text-sm">Aucun autre groupe {level} avec un enseignant actif. Créez un groupe ou changez son enseignant.</p>}
    {groups.failure&&<button type="button" className="mt-2 font-semibold text-navy underline" onClick={groups.reload}>Réessayer</button>}
    {failure&&<p role="alert" className="mt-4 text-red-700">{failure}</p>}
    <div className="mt-6 flex flex-col-reverse gap-3 sm:flex-row sm:justify-end">
      <button type="button" className={secondaryButton} disabled={busy} onClick={onClose}>Annuler</button>
      <button type="button" className="btn justify-center disabled:opacity-60" disabled={busy||!target} onClick={submit}>{busy?'Enregistrement…':'Confirmer'}</button>
    </div>
  </Modal>);
}
