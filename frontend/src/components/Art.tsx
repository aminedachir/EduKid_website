import {motion} from 'framer-motion';
import type {ReactNode} from 'react';
const N='#0F4C8A',G='#0E8A5F';
export const Star=({x,y,s=1,c=G}:{x:number;y:number;s?:number;c?:string})=>(<g transform={`translate(${x} ${y}) scale(${s})`} fill={c}><rect x="-10" y="-10" width="20" height="20" rx="3"/><rect x="-10" y="-10" width="20" height="20" rx="3" transform="rotate(45)"/></g>);
export const Reveal=({children,className,delay=0}:{children:ReactNode;className?:string;delay?:number})=>(<motion.div className={className} initial={{opacity:0,y:28}} whileInView={{opacity:1,y:0}} viewport={{once:true,margin:'-60px'}} transition={{delay,duration:.6}}>{children}</motion.div>);
export const Hospital=()=>(<svg viewBox="0 0 300 240" className="w-full max-w-sm" aria-hidden="true">
  <rect x="60" y="50" width="180" height="180" rx="16" fill="#fff"/><rect x="20" y="110" width="50" height="120" rx="10" fill="#BFE0F5"/><rect x="230" y="110" width="50" height="120" rx="10" fill="#BFE0F5"/>
  <path d="M138 68h24v18h18v24h-18v18h-24v-18h-18V86h18Z" fill={G}/>
  {[85,135,185].map(x=><rect key={x} x={x} y="145" width="30" height="30" rx="8" fill={N}/>)}<rect x="130" y="190" width="40" height="40" rx="12" fill={G}/><Star x={265} y={55} c="#F5B83D"/></svg>);
