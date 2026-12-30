import {useParams} from 'react-router-dom';
import LessonWorkspace from '../../../components/lessons/LessonWorkspace';
import {adminPath} from '../../../components/admin/nav';
import ActionDialog from './ActionDialog';

export default function Content(){
  const {lessonId}=useParams();
  return <LessonWorkspace base="/admin/lessons" id={Number(lessonId)} back={adminPath('lecons')}
    access={lesson=>lesson.status==='archived'
      ?{editable:false,notice:'Cette leçon est archivée : restaurez-la pour la modifier.'}:{editable:true}}
    publish={(lesson,close,done)=><ActionDialog lesson={lesson} action="publish" onClose={close} onDone={done}/>}/>;
}
