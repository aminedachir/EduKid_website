import {useMemo} from 'react';
import {Link,useLocation,useParams} from 'react-router-dom';
import {ArrowLeft} from 'lucide-react';
import type {ChildLesson} from '../../api/child';
import {contentApi} from '../../api/lessonContent';
import {ROLES} from '../../auth/roles';
import LessonView from '../../components/lessons/LessonView';
import {useLoad} from '../hospital/groups/shared';
import ChildNotice,{problem} from './ChildNotice';
import CompleteLesson from './CompleteLesson';
import usePageTitle from './usePageTitle';

export default function Lesson(){
  const id=Number(useParams().lessonId);
  // The list page the child came from, so that "back" returns to it.
  const from=(useLocation().state as {from?:string}|null)?.from;
  const back=ROLES.CHILD.path+(from?.startsWith('?')?from:'');
  // The server answers 404 for any lesson that is not this child's.
  const client=useMemo(()=>contentApi<ChildLesson>('/child/lessons',id),[id]);
  const {data,failure,error,reload}=useLoad(client.load,`child-lesson-${id}`);
  usePageTitle(data&&data.lesson.id===id?data.lesson.title:'Ma leçon');
  const backLink=(<Link to={back} className="btn btn-alt w-fit gap-2 !text-navy"><ArrowLeft aria-hidden size={20}/>Retour à mes leçons</Link>);

  return(<div className="child-space bg-navy-soft py-8 md:py-12"><div className="wrap grid grid-cols-1 gap-6">
    <div className="mx-auto w-full max-w-3xl">{backLink}</div>
    {failure==='missing'?<ChildNotice alert title="Cette leçon n’est pas disponible" text="Retourne à tes leçons pour en choisir une autre."/>
    :failure?<ChildNotice alert {...problem(error)}>
      <button type="button" className="btn" onClick={reload}>Réessayer</button></ChildNotice>
    :!data||data.lesson.id!==id?<div role="status" className="mx-auto h-96 w-full max-w-3xl animate-pulse rounded-3xl bg-white motion-reduce:animate-none">
      <span className="sr-only">Chargement de ta leçon…</span></div>
    :<>
      <LessonView lesson={data.lesson} blocks={data.blocks} resources={data.resources} load={client.file} learner
        emptyText={data.resources.length?'Regarde les ressources juste en dessous.':'Cette leçon n’est pas encore prête. Reviens un peu plus tard.'}/>
      <CompleteLesson key={id} lessonId={id} status={data.lesson.progress_status}/>
      <div className="mx-auto w-full max-w-3xl">{backLink}</div>
    </>}
  </div></div>);
}
