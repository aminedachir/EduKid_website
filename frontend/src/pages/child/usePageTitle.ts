import {useEffect} from 'react';

export default function usePageTitle(title:string){
  useEffect(()=>{
    const before=document.title;
    document.title=`${title} | EduKid`;
    return()=>{document.title=before};
  },[title]);
}
