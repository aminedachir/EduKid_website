import {useParams} from 'react-router-dom';
import {listOwnTargets} from '../../../api/teaching';
import LessonWorkspace from '../../../components/lessons/LessonWorkspace';
import {teacherPath} from '../../../components/teacher/nav';
import {LoadFailed,useLoad} from '../../hospital/groups/shared';
import ActionDialog from './ActionDialog';
import {rights} from './shared';

export default function Content(){
  const {lessonId}=useParams();
  const targets=useLoad(listOwnTargets,'teaching-targets');
  if(targets.failure)return <LoadFailed text="Impossible de charger vos matières." retry={targets.reload}/>;
  if(!targets.data)return <p role="status">Chargement…</p>;
  const own=targets.data;
  return <LessonWorkspace base="/teacher/lessons" id={Number(lessonId)} back={teacherPath('lecons')}
    access={lesson=>{const {edit,blocked}=rights(lesson,own);
      return {editable:edit,notice:edit?'':blocked||'Cette leçon est archivée : elle est en lecture seule.'}}}
    publish={(lesson,close,done)=><ActionDialog lesson={lesson} action="publish" onClose={close} onDone={done}/>}/>;
}
