import type {ReactNode} from 'react';
import axios from 'axios';
import Mascot from '../../components/Mascot';

/** One calm panel for every empty and error state of the child pages. */
export default function ChildNotice({title,text,alert=false,level=1,children}:
  {title:string;text:string;alert?:boolean;level?:1|3;children?:ReactNode}){
  const Title=level===1?'h1':'h3';
  return(<div role={alert?'alert':undefined} className="mx-auto w-full max-w-3xl rounded-3xl border border-navy/10 bg-white px-6 py-10 text-center">
    <Mascot mood="think" className="mx-auto w-24"/>
    <Title className="mt-4 !text-2xl">{title}</Title>
    <p className="mx-auto mt-2 max-w-md">{text}</p>
    {children&&<div className="mt-6 flex flex-col items-center justify-center gap-4 sm:flex-row">{children}</div>}
  </div>);
}

/** What to tell a child when a request fails. */
export function problem(error:unknown){
  const response=axios.isAxiosError(error)?error.response:undefined;
  if(axios.isAxiosError(error)&&!response)return {title:'Pas de connexion',
    text:'Vérifie la connexion Internet, puis réessaie.'};
  if(response?.status===403)return {title:'Tes leçons sont en pause',
    text:'Elles ne sont pas disponibles pour le moment. Demande de l’aide à un adulte.'};
  return {title:'Oups, un petit problème',text:'Réessaie dans un instant, ou demande de l’aide à un adulte.'};
}
