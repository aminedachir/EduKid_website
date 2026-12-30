import {useState} from 'react';
import {changeOwnLessonStatus,Lesson} from '../../../api/lessons';
import Modal,{secondaryButton} from '../../../components/admin/Modal';
import {TEACHER_ACTIONS,TeacherAction,teacherError} from './shared';

export default function ActionDialog({lesson,action,onClose,onDone}:{lesson:Lesson;action:TeacherAction;
  onClose:()=>void;onDone:(saved:Lesson)=>void}){
  const [busy,setBusy]=useState(false);
  const [failure,setFailure]=useState('');
  const {title,label,explain}=TEACHER_ACTIONS[action];
  async function confirm(){
    setBusy(true);setFailure('');
    try{onDone(await changeOwnLessonStatus(lesson.id,action))}
    catch(error){setFailure(teacherError(error));setBusy(false)}
  }
  return(<Modal title={title} onClose={onClose} busy={busy}>
    <p className="mt-4 break-words font-semibold text-navy-dark">{lesson.title}</p>
    <p className="mt-2">{explain}</p>
    {failure&&<p role="alert" className="mt-4 !text-red-700">{failure}</p>}
    <div className="mt-6 flex flex-col-reverse gap-3 sm:flex-row sm:justify-end">
      <button type="button" className={secondaryButton} disabled={busy} onClick={onClose}>Annuler</button>
      <button type="button" className="btn justify-center disabled:opacity-60" disabled={busy} onClick={confirm}>
        {busy?'Veuillez patienter…':label}</button>
    </div>
  </Modal>);
}
