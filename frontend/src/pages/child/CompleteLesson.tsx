import {useState} from 'react';
import axios from 'axios';
import {CheckCircle2} from 'lucide-react';
import {completeLesson,ProgressStatus} from '../../api/child';
import {problem} from './ChildNotice';

export default function CompleteLesson({lessonId,status}:{lessonId:number;status:ProgressStatus}){
  const [done,setDone]=useState(status==='COMPLETED');
  const [busy,setBusy]=useState(false);
  const [message,setMessage]=useState('');
  async function complete(){
    setBusy(true);setMessage('');
    try{await completeLesson(lessonId);setDone(true)}
    catch(error){
      setMessage(axios.isAxiosError(error)&&error.response?.status===404
        ?'Cette leçon n’est plus disponible.':problem(error).text);
    }
    setBusy(false);
  }
  return(<div className="mx-auto grid w-full max-w-3xl justify-items-center gap-3 rounded-3xl border border-navy/10 bg-white p-6 text-center">
    <div role="status">{done&&<p className="flex items-center gap-2 text-lg font-semibold text-leaf-dark">
      <CheckCircle2 aria-hidden className="shrink-0"/>Tu as terminé cette leçon.</p>}</div>
    {!done&&<><p>Tu as fini de lire ?</p>
      <button type="button" className="btn w-full gap-2 disabled:opacity-60 sm:w-auto" disabled={busy} onClick={()=>void complete()}>
        <CheckCircle2 aria-hidden size={20}/>{busy?'Enregistrement…':'J’ai terminé cette leçon'}</button></>}
    {message&&<p role="alert" className="!text-red-700">{message}</p>}
  </div>);
}
