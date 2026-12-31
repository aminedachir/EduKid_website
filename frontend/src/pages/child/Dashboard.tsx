import {useEffect,useRef} from 'react';
import {useSearchParams} from 'react-router-dom';
import {CHILD_PER_PAGE,getProgressSummary,listChildLessons} from '../../api/child';
import {useAuth} from '../../auth/AuthContext';
import Pager from '../../components/assignments/Pager';
import Mascot from '../../components/Mascot';
import {useLoad} from '../hospital/groups/shared';
import ChildNotice,{problem} from './ChildNotice';
import LessonCard from './LessonCard';
import ProgressOverview from './ProgressOverview';
import usePageTitle from './usePageTitle';

export default function Dashboard(){
  const {user}=useAuth();
  // The page number stays in the address, so "back" from a lesson returns to it.
  const [params,setParams]=useSearchParams();
  const asked=Number(params.get('page'));
  const page=Number.isInteger(asked)&&asked>=1&&asked<=1_000_000?asked:1;
  usePageTitle('Mes leçons');
  const heading=useRef<HTMLHeadingElement>(null);
  const {data,failure,error,loading,reload}=useLoad(signal=>listChildLessons(page,signal),`child-lessons-${page}`);
  const summary=useLoad(getProgressSummary,'child-progress');
  // A new page of lessons starts at the top of the list, for the eye and the keyboard.
  function show(next:number){
    setParams(next>1?{page:String(next)}:{});
    heading.current?.scrollIntoView();
    heading.current?.focus({preventScroll:true});
  }

  // Lessons may have been withdrawn since this page number was chosen.
  const beyond=!!data&&data.page===page&&page>1&&!data.items.length;
  useEffect(()=>{if(beyond)setParams({},{replace:true})},[beyond,setParams]);

  if(!user)return null;
  return(<div className="child-space bg-navy-soft py-8 md:py-12"><div className="wrap grid grid-cols-1 gap-8">
    <header className="seyes flex flex-col items-center gap-4 rounded-3xl border border-navy/10 p-6 text-center sm:flex-row sm:gap-8 sm:p-8 sm:text-left">
      <Mascot mood="cheer" className="w-28 shrink-0 sm:w-36"/>
      <div className="min-w-0">
        <h1 className="[overflow-wrap:anywhere] !text-3xl md:!text-5xl">Bonjour, {user.full_name}</h1>
        <p className="mt-3 text-lg">Bienvenue ! Choisis une leçon et avance à ton rythme.</p>
      </div>
    </header>

    {!failure&&<ProgressOverview data={summary.data} failed={!!summary.failure} retry={summary.reload}/>}

    <section aria-labelledby="mes-lecons" className="grid grid-cols-1 gap-5">
      <h2 id="mes-lecons" ref={heading} tabIndex={-1} className="scroll-mt-28">Mes leçons</h2>
      {failure?<ChildNotice alert level={3} {...problem(error)}>
        <button type="button" className="btn" onClick={()=>{reload();summary.reload()}}>Réessayer</button></ChildNotice>
      :!data||beyond||(loading&&data.page!==page)?<div role="status" className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        <span className="sr-only">Chargement de tes leçons…</span>
        {[1,2,3].map(n=><div key={n} aria-hidden className="h-48 animate-pulse rounded-2xl bg-white motion-reduce:animate-none"/>)}</div>
      :data.total===0?<ChildNotice level={3} title="Pas encore de leçon" text="Tes leçons apparaîtront ici dès qu’elles seront prêtes.">
        <button type="button" className="btn" disabled={loading} onClick={()=>{reload();summary.reload()}}>{loading?'Actualisation…':'Actualiser'}</button>
      </ChildNotice>
      :<>
        <ul className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">{data.items.map(lesson=><LessonCard key={lesson.id} lesson={lesson}/>)}</ul>
        <Pager page={page} total={data.total} perPage={CHILD_PER_PAGE} busy={loading} onPage={show}/>
      </>}
    </section>
  </div></div>);
}
