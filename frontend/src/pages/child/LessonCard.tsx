import {Link,useLocation} from 'react-router-dom';
import {BookOpen} from 'lucide-react';
import ProgressBadge from './ProgressBadge';
import type {ChildLesson} from '../../api/child';
import {ROLES} from '../../auth/roles';

// Exercise-book covers: the colour only helps a child find a lesson again.
const COVERS=['border-l-leaf','border-l-navy','border-l-[#F5B83D]','border-l-[#FF9C8A]'];

export default function LessonCard({lesson}:{lesson:ChildLesson}){
  const {search}=useLocation();
  return(<li className={`flex min-w-0 flex-col rounded-2xl rounded-l-md border border-l-[12px] border-navy/10 bg-white p-5 shadow-md shadow-navy/10 ${COVERS[lesson.id%COVERS.length]}`}>
    <ProgressBadge status={lesson.progress_status}/>
    <p className="mt-3 text-sm font-semibold text-leaf-dark [overflow-wrap:anywhere]">{lesson.subject.name}</p>
    <h3 className="mt-1 [overflow-wrap:anywhere]">{lesson.title}</h3>
    {lesson.description&&<p className="mt-2 line-clamp-3 [overflow-wrap:anywhere]">{lesson.description}</p>}
    <div className="mt-auto pt-5">
      <Link to={`${ROLES.CHILD.path}/lecons/${lesson.id}`} state={{from:search}} aria-label={`Ouvrir la leçon : ${lesson.title}`} className="btn w-full gap-2">
        <BookOpen aria-hidden size={20}/>Ouvrir la leçon</Link>
    </div>
  </li>);
}
