import {Link} from 'react-router-dom';
import {motion} from 'framer-motion';
import {BookOpen,PencilLine,TrendingUp,Clock,Heart,Smile,ArrowRight} from 'lucide-react';
import type {Item} from '../components/Cards';
import Mascot from '../components/Mascot';
import {Hospital,Reveal} from '../components/Art';
import Collage from '../components/Collage';
import Exercise from '../components/Exercise';
const features:Item[]=[[BookOpen,'Leçons de français','Des leçons courtes et adaptées au niveau de chaque élève, au primaire, au CEM et au lycée.'],[PencilLine,'Exercices et évaluations','L’enfant s’entraînera et comprendra ses erreurs tout de suite.'],[TrendingUp,'Suivi des progrès','Les équipes verront ce qui est acquis et ce qui reste à revoir.']];
const benefits:Item[]=[[Clock,'À son rythme','Une séance peut s’arrêter pour un soin et reprendre plus tard.'],[Heart,'Garder confiance','Rester en lien avec le programme facilite le retour en classe.'],[Smile,'Apprendre avec plaisir','Des activités ludiques, prévues pour changer les idées.']];
const steps=[['L’hôpital inscrit l’enfant','Il indique son cycle et son année scolaire.'],['Les enseignants sont affectés','L’administrateur définit leurs matières et leurs niveaux.'],['Les groupes sont formés','L’hôpital réunit les enfants de même niveau avec un enseignant.'],['Les leçons arrivent bientôt','Les activités d’apprentissage sont en préparation.']];
const cycles=[['Primaire','1AP · 2AP · 3AP · 4AP · 5AP','bg-navy-soft'],['CEM','1AM · 2AM · 3AM · 4AM','bg-[#FFF0EC]'],['Lycée','1AS · 2AS · 3AS','bg-leaf-soft']];
export default function Home(){return(<>
<section className="dots relative overflow-hidden pb-6 pt-14 text-center">
  <div aria-hidden className="absolute -left-40 top-0 h-96 w-96 rounded-full bg-leaf/20 blur-3xl"/><div aria-hidden className="absolute -right-40 top-40 h-96 w-96 rounded-full bg-navy/20 blur-3xl"/>
  <motion.div className="wrap relative" initial={{opacity:0,y:24}} animate={{opacity:1,y:0}} transition={{duration:.7}}>
    <h1 className="mx-auto max-w-4xl !text-[2.75rem] !leading-[1.05] sm:!text-7xl lg:!text-8xl">À l’hôpital, l’école continue.</h1>
    <p className="mx-auto mt-6 max-w-xl text-lg">Du primaire au lycée, à commencer par le français : pour que chaque enfant hospitalisé garde le lien avec sa classe.</p>
    <div className="mt-8 flex flex-wrap justify-center gap-4"><Link to="/contact" className="btn gap-2">Proposer EduKid à mon hôpital <ArrowRight size={18}/></Link><a href="#apercu" className="btn btn-alt">Voir la démonstration</a></div>
  </motion.div>
  <Collage/>
</section>
<section className="section wrap"><Reveal className="grid items-center gap-10 md:grid-cols-2">
  <div className="relative mx-auto w-full max-w-sm"><div aria-hidden className="absolute inset-0 -rotate-6 rounded-[3rem] bg-leaf-soft"/><img src="/logo.png" alt="Logo EduKid" className="relative w-full rotate-2 rounded-[3rem] bg-white p-3 shadow-2xl shadow-navy/20"/></div>
  <div className="min-w-0"><h2 className="lg:!text-5xl">Une maladie ne devrait pas interrompre l’apprentissage</h2><p className="mt-5 text-lg">EduKid relie les hôpitaux, les enfants, les enseignants et les administrateurs pour que chaque enfant garde le fil de sa scolarité.</p></div>
</Reveal></section>
<section aria-labelledby="niveaux" className="wrap pb-6 text-center"><h2 id="niveaux" className="md:!text-5xl">Les niveaux concernés</h2><p className="mt-3 text-lg">La première version d’EduKid se concentre sur le français.</p>
<ul className="mt-8 grid gap-5 md:grid-cols-3">{cycles.map(([name,grades,tone])=><li key={name} className={`rounded-[2rem] p-7 ${tone}`}><h3 className="!text-3xl">{name}</h3><p className="mt-2 font-semibold text-navy-dark">{grades}</p></li>)}</ul></section>
<section className="section bg-[#FFF6DF]"><div className="wrap text-center"><h2 className="md:!text-5xl">Comment ça marche</h2>
<ol className="mt-12 grid gap-10 md:grid-cols-4">{steps.map(([t,d],i)=><li key={t}><Reveal delay={i*.12}>
<div className={`relative mx-auto grid h-40 w-40 place-items-center transition duration-300 hover:rotate-3 hover:scale-105 ${['rounded-[42%_58%_60%_40%] bg-[#BFE0F5]','rounded-[60%_40%_40%_60%] bg-[#FFD9CF]','rounded-[45%_55%_35%_65%] bg-leaf-soft','rounded-[55%_45%_60%_40%] bg-[#FFE39A]'][i]}`}>
{i===2?<Mascot className="w-28"/>:<svg viewBox="0 0 100 100" className="w-24" aria-hidden="true" fill="#0F4C8A">
{i===0&&<><rect x="20" y="28" width="60" height="62" rx="8"/><path d="M44 36h12v9h9v12h-9v9H44v-9h-9V45h9Z" fill="#fff"/><path d="M14 30L50 8l36 22Z" fill="#0E8A5F"/></>}
{i===1&&<><rect x="8" y="15" width="84" height="58" rx="8"/><text x="50" y="55" textAnchor="middle" fontSize="30" fill="#fff">Abc</text><path d="M30 73l-10 20M70 73l10 20" stroke="#0F4C8A" strokeWidth="7" strokeLinecap="round"/></>}
{i===3&&<><rect x="12" y="55" width="20" height="35" rx="5"/><rect x="40" y="38" width="20" height="52" rx="5"/><rect x="68" y="18" width="20" height="72" rx="5" fill="#0E8A5F"/></>}
</svg>}<span className="absolute -top-1 left-0 grid h-11 w-11 place-items-center rounded-full bg-navy font-display text-xl text-white">{i+1}</span></div>
<h3 className="mt-5">{t}</h3><p className="mt-2">{d}</p></Reveal></li>)}</ol></div></section>
<section className="section wrap"><h2 className="text-center md:!text-5xl">Ton aventure en français</h2><p className="mt-3 text-center text-lg">Bientôt disponible : lire, s’entraîner, voir ses progrès.</p>
<div className="mt-12 space-y-8">{features.map(([Icon,t,d],i)=><Reveal key={t}><div className={`group flex flex-col items-center gap-8 p-8 md:p-10 ${i%2?'md:flex-row-reverse':'md:flex-row'} ${['rounded-[3rem_8rem_3rem_3rem] bg-navy-soft','rounded-[8rem_3rem_3rem_3rem] bg-[#FFF0EC]','rounded-[3rem_3rem_8rem_3rem] bg-leaf-soft'][i]}`}>
<div aria-hidden className="flex h-40 w-full max-w-xs items-center justify-center gap-3">
{i===0&&['1','2','3'].map(n=><span key={n} className={`grid h-20 w-20 place-items-center rounded-full bg-navy font-display text-3xl text-white shadow-[0_8px_0_#0A3563] transition group-hover:-translate-y-2 ${n==='2'?'mt-16':'mb-8'}`}>{n}</span>)}
{i===1&&['le','la','les'].map((w,k)=><span key={w} className="float rounded-2xl bg-white px-5 py-4 font-display text-3xl font-extrabold text-navy shadow-xl" style={{animationDelay:`${-k*2}s`}}>{w}</span>)}
{i===2&&[56,80,56].map((z,k)=><span key={k} style={{fontSize:z}} className="text-[#F5B83D] drop-shadow transition duration-500 group-hover:rotate-[72deg]">★</span>)}
</div><div className="text-center md:text-left"><Icon className="mx-auto text-leaf md:mx-0" size={34}/><h3 className="mt-3 !text-3xl">{t}</h3><p className="mt-2 inline-block rounded-full bg-white px-3 py-1 text-sm font-semibold text-leaf-dark">Bientôt</p><p className="mt-2 max-w-md">{d}</p></div></div></Reveal>)}</div></section>
<section className="section bg-navy text-white"><div className="wrap"><h2 className="text-center !text-white md:!text-5xl">Notre objectif : continuer d’apprendre</h2>
<div className="mt-14 grid gap-12 md:grid-cols-3">{benefits.map(([Icon,t,d],i)=><Reveal key={t} delay={i*.15}><p className={`relative rounded-[2rem] p-7 text-center font-display text-2xl font-extrabold text-navy-dark after:absolute after:-bottom-3 after:left-10 after:h-7 after:w-7 after:rotate-45 after:bg-inherit ${['bg-[#FFE39A] md:-rotate-2','bg-[#FFD9CF] md:rotate-1','bg-[#BFE0F5] md:-rotate-1'][i]}`}>{['Avancer à son rythme','Rester avec sa classe','Apprendre en s’amusant'][i]}</p>
<div className="mt-8 flex gap-3"><Icon className="shrink-0 text-[#F5B83D]"/><div><h3 className="!text-white">{t}</h3><p>{d}</p></div></div></Reveal>)}</div></div></section>
<section className="wrap"><Reveal className="grid items-center gap-8 rounded-[2.5rem] bg-gradient-to-br from-navy to-navy-dark p-8 text-white md:grid-cols-2 md:p-14">
  <div><h2 className="!text-white">Pour les hôpitaux et institutions</h2><p className="mt-4">Offrez à vos jeunes patients un cadre scolaire : inscription des enfants, groupes par niveau et enseignants avec leurs matières.</p><Link to="/contact" className="btn mt-7">Nous contacter</Link></div>
  <div className="flex justify-center"><Hospital/></div></Reveal></section>
<section id="apercu" className="section dots scroll-mt-24"><Reveal className="wrap max-w-4xl"><h2 className="text-center md:!text-5xl">Aperçu d’une future leçon de français</h2><p className="mt-3 text-center">Démonstration : les leçons ne sont pas encore disponibles dans les comptes.</p><div className="mt-12 md:-rotate-1"><Exercise/></div></Reveal></section>
<section className="relative overflow-hidden bg-leaf-soft py-24 text-center"><div aria-hidden className="float absolute -left-10 top-8 h-32 w-32 rounded-full bg-leaf/20"/><div aria-hidden className="float absolute -right-8 bottom-6 h-44 w-44 rounded-[35%] bg-navy/10"/>
  <Reveal className="wrap relative"><motion.div whileHover={{rotate:8,scale:1.08}} className="mx-auto w-40"><Mascot mood="cheer" className="w-full"/></motion.div><h2 className="mx-auto mt-4 max-w-2xl md:!text-5xl">On continue d’apprendre ensemble ?</h2><p className="mt-4">Parlons de votre service pédiatrique.</p><Link to="/contact" className="btn mt-7">Prendre contact</Link></Reveal></section>
</>)}
