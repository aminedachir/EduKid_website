type Mood='happy'|'cheer'|'think';
/* Nejmi : l’étoile à huit branches du logo, coiffée pour l’école */
export default function Mascot({mood='happy',className='w-32'}:{mood?:Mood;className?:string}){
  const n='#0A3563';
  return(<svg viewBox="0 0 200 220" className={className} role="img" aria-label="Nejmi, l’étoile mascotte d’EduKid">
    <ellipse cx="100" cy="210" rx="50" ry="7" fill={n} opacity=".12"/>
    <path d={mood==='cheer'?'M45 120L12 75M155 120l33-45':'M45 135l-28 25M155 135l28 25'} stroke="#0A6B4A" strokeWidth="14" strokeLinecap="round"/>
    <path d="M80 180v22M120 180v22" stroke="#0A6B4A" strokeWidth="16" strokeLinecap="round"/>
    <g fill="#14A873" stroke="#14A873" strokeWidth="18" strokeLinejoin="round"><path d="M45 65h110v110H45Z"/><path d="M100 42l78 78-78 78-78-78Z"/></g>
    {[75,125].map(x=><g key={x}><circle cx={x} cy="112" r="17" fill="#fff"/><circle cx={x+(mood==='think'?5:0)} cy={mood==='think'?106:114} r="9" fill={n}/><circle cx={x+3} cy="109" r="3" fill="#fff"/></g>)}
    <circle cx="55" cy="142" r="9" fill="#FF9C8A"/><circle cx="145" cy="142" r="9" fill="#FF9C8A"/>
    {mood==='think'?<path d="M88 150h24" stroke={n} strokeWidth="6" strokeLinecap="round"/>:<path d="M80 142q20 34 40 0Z" fill={n} stroke={n} strokeWidth="5" strokeLinejoin="round"/>}
    <path d="M52 48l48-24 48 24-48 24Z" fill={n}/><path d="M74 60v16q26 12 52 0V60l-26 13Z" fill={n}/><path d="M145 49v32" stroke="#F5B83D" strokeWidth="5"/><circle cx="145" cy="84" r="7" fill="#F5B83D"/>
  </svg>);
}
