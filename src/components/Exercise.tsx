import {useState} from 'react';
import {motion} from 'framer-motion';
import Mascot from './Mascot';
const questions=[
  {q:'___ porte est verte.',c:['Le','La','Les'],a:'La',why:'« Porte » est un nom féminin.'},
  {q:'___ chat dort.',c:['La','Le','Des'],a:'Le',why:'« Chat » est un nom masculin.'},
  {q:'Lina ___ un livre.',c:['lit','lis','lisent'],a:'lit',why:'Avec « Lina » (elle), on écrit « lit ».'}];
export default function Exercise(){
  const [i,setI]=useState(0),[pick,setPick]=useState('');
  const end=i===questions.length,cur=questions[i],ok=!end&&pick===cur.a;
  return(<div className="rounded-[2.5rem] border-4 border-navy bg-white p-6 shadow-[0_10px_0_#0F4C8A] md:p-10">
    <div className="h-4 overflow-hidden rounded-full bg-navy-soft" role="progressbar" aria-label="Progression" aria-valuenow={i} aria-valuemin={0} aria-valuemax={3}><motion.div className="h-full rounded-full bg-[#F5B83D]" initial={false} animate={{width:`${i/3*100}%`}}/></div>
    <div className="mt-6 grid items-center gap-6 md:grid-cols-[10rem_1fr]">
      <motion.div key={`${i}${pick}`} animate={ok?{y:[0,-20,0]}:pick?{x:[0,-8,8,0]}:{}} className="mx-auto"><Mascot mood={end||ok?'cheer':pick?'think':'happy'} className="w-36"/></motion.div>
      <div aria-live="polite">{end?<><h3 className="!text-3xl">Bravo, leçon terminée !</h3><p className="mt-2 text-3xl text-[#F5B83D]" aria-label="3 étoiles">★★★</p><button className="btn mt-4" onClick={()=>{setI(0);setPick('')}}>Recommencer</button></>:<>
        <p className="font-display text-2xl font-extrabold text-navy-dark">{cur.q}</p>
        <div className="mt-4 flex flex-wrap gap-3">{cur.c.map(c=><button key={c} disabled={ok} aria-pressed={pick===c} onClick={()=>setPick(c)} className={`min-w-20 rounded-2xl border-2 px-5 py-3 text-lg font-semibold transition hover:-translate-y-1 ${pick!==c?'border-navy/20 bg-white text-navy shadow-[0_4px_0_#c3d6ea]':ok?'border-leaf bg-leaf text-white':'border-amber-500 bg-amber-100 text-amber-900'}`}>{c}</button>)}</div>
        <p className="mt-4 min-h-12">{!pick?'Choisis la bonne réponse.':ok?`Bravo ! ${cur.why}`:'Presque ! Essaie encore.'}</p>
        {ok&&<button className="btn" onClick={()=>{setI(i+1);setPick('')}}>Continuer</button>}</>}
      </div></div></div>);
}
