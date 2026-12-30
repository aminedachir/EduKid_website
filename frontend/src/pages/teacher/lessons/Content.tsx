import {useParams} from 'react-router-dom';
import {listOwnAssignments} from '../../../api/assignments';
import LessonWorkspace from '../../../components/lessons/LessonWorkspace';
import {teacherPath} from '../../../components/teacher/nav';
import {LoadFailed,useLoad} from '../../hospital/groups/shared';
import ActionDialog from './ActionDialog';
import {rights} from './shared';

export default function Content(){
  const {lessonId}=useParams();
  const assignments=useLoad(listOwnAssignments,'assignments');
  if(assignments.failure)return <LoadFailed text="Impossible de charger vos affectations." retry={assignments.reload}/>;
  if(!assignments.data)return <p role="status">Chargement…</p>;
  const own=assignments.data;
  return <LessonWorkspace base="/teacher/lessons" id={Number(lessonId)} back={teacherPath('lecons')}
    access={lesson=>{const {edit,blocked}=rights(lesson,own);
      return {editable:edit,notice:edit?'':blocked||'Cette leçon est archivée : elle est en lecture seule.'}}}
    publish={(lesson,close,done)=><ActionDialog lesson={lesson} action="publish" onClose={close} onDone={done}/>}/>;
}
