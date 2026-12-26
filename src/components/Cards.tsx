import type {LucideIcon} from 'lucide-react';
import {Reveal} from './Art';
export type Item=[LucideIcon,string,string];
export default function Cards({items}:{items:Item[]}){
  return(<div className="mt-12 grid gap-5 md:grid-cols-2">{items.map(([Icon,title,text],i)=>
    <Reveal key={title} delay={i*.1} className={i===0?'md:row-span-2':''}><div className={`group relative h-full overflow-hidden rounded-[2rem] p-8 transition duration-300 hover:shadow-2xl ${i===0?'bg-navy text-white [&_h3]:text-white md:[&_h3]:text-3xl flex flex-col justify-end':i===1?'bg-leaf-soft':'bg-navy-soft'}`}>
      <Icon aria-hidden className="absolute -right-6 -top-6 h-36 w-36 opacity-10 transition duration-500 group-hover:rotate-12 group-hover:scale-110"/>
      <Icon className="mb-4" size={36}/><h3>{title}</h3><p className="mt-2 max-w-md">{text}</p></div></Reveal>)}</div>);
}
