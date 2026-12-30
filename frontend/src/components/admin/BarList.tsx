import {motion} from 'framer-motion';

export type Bar={key:number|string;label:string;value:number};
export const formatNumber=(value:number)=>value.toLocaleString('fr-FR');

// Bars are scaled to the largest value; the number is always written beside them.
export default function BarList({bars,max,color='bg-navy'}:{bars:Bar[];max:number;color?:string}){
  return(<ul className="mt-4 grid gap-4">{bars.map(({key,label,value})=><li key={key}>
    <div className="flex items-baseline justify-between gap-3"><span className="min-w-0 break-words">{label}</span>
      <span className="font-semibold text-navy-dark">{formatNumber(value)}</span></div>
    <div aria-hidden className="mt-1 h-3 overflow-hidden rounded-full bg-navy-soft">
      <motion.div className={`h-full origin-left rounded-full ${color}`} style={{width:`${max?value/max*100:0}%`}}
        initial={{scaleX:0}} animate={{scaleX:1}} transition={{duration:.5}}/></div>
  </li>)}</ul>);
}
