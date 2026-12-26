import Mascot from './Mascot';
import {Star} from './Art';
const photo='rounded-[1.75rem] border-4 border-white bg-white object-cover shadow-2xl shadow-navy/25 md:border-8';
const small=[
  {f:'hospital-learning',w:640,h:801,alt:'Une fillette rousse lit un livre illustré à une petite table',box:'md:absolute md:bottom-0 md:left-0 md:w-[24%]',img:'aspect-square object-top md:aspect-[4/5]',d:'-2s'},
  {f:'hospital-tablet',w:640,h:640,alt:'Un garçon aux cheveux bouclés regarde attentivement une tablette',box:'md:absolute md:right-0 md:top-0 md:w-[23%]',img:'aspect-square',d:'-4s'},
  {f:'hospital-writing',w:800,h:533,alt:'Un garçon écrit dans son cahier, devant une tablette et un manuel',box:'col-span-2 md:absolute md:bottom-0 md:right-[2%] md:w-[33%]',img:'aspect-[3/2]',d:'-1s'}];
const chip='float absolute z-10 rounded-2xl bg-white px-4 py-2 font-display text-lg font-extrabold shadow-xl md:text-2xl';
export default function Collage(){return(
  <div className="relative mx-auto mt-12 grid max-w-5xl grid-cols-2 gap-3 px-4 pb-10 md:mt-14 md:block md:aspect-[16/11] md:px-0 md:pb-0">
    <div aria-hidden className="absolute inset-x-[8%] inset-y-[4%] -rotate-3 rounded-[40%_60%_55%_45%] bg-leaf-soft"/>
    <img src="/images/hospital-reading.jpg" width={1600} height={1067} fetchPriority="high" alt="Une fillette utilise une tablette, installée dans un lit d’hôpital avec sa peluche" className={`${photo} relative col-span-2 aspect-[3/2] w-full md:absolute md:left-[13%] md:top-[6%] md:w-[73%]`}/>
    {small.map(p=><div key={p.f} className={`relative ${p.box}`}><img src={`/images/${p.f}.jpg`} width={p.w} height={p.h} alt={p.alt} className={`${photo} float w-full ${p.img}`} style={{animationDelay:p.d}}/></div>)}
    <span aria-hidden className={`${chip} -top-5 left-2 text-navy md:left-[3%] md:top-[5%]`}>Bonjour !</span>
    <span aria-hidden className={`${chip} right-[2%] top-[42%] hidden text-leaf md:block`} style={{animationDelay:'-3s'}}>Bravo</span>
    <div className="float absolute -bottom-2 right-1 z-10 w-16 md:bottom-0 md:left-[27%] md:right-auto md:w-[11%]"><Mascot mood="cheer" className="w-full"/></div>
    <svg aria-hidden viewBox="0 0 100 100" className="float absolute left-[5%] top-[24%] hidden w-16 md:block"><Star x={30} y={30} s={1.6}/><Star x={75} y={70} c="#F5B83D"/></svg>
  </div>);}
