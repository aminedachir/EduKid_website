import {useEffect,useRef,useState} from 'react';
import {useNavigate} from 'react-router-dom';

/** Asks before unsaved input is lost: links, sign-out, the back button, reload and closing the tab. */
export function useLeaveGuard(dirty:boolean){
  const navigate=useNavigate();
  const [leave,setLeave]=useState<()=>void>();
  const allowed=useRef(false);

  useEffect(()=>{
    if(!dirty)return;
    allowed.current=false;
    const proceed=(action:()=>void)=>setLeave(()=>()=>{allowed.current=true;setLeave(undefined);action()});

    const unload=(event:BeforeUnloadEvent)=>{if(!allowed.current){event.preventDefault();event.returnValue=''}};
    const click=(event:MouseEvent)=>{
      if(allowed.current||event.button||event.ctrlKey||event.metaKey||event.shiftKey||event.altKey)return;
      const target=(event.target as Element).closest('a[href],[data-logout]');
      if(!target)return;
      const link=target instanceof HTMLAnchorElement?target:null;
      if(link&&(link.origin!==location.origin||link.target==='_blank'))return; // reload warning covers it
      event.preventDefault();event.stopPropagation();
      proceed(link?()=>navigate(link.pathname+link.search+link.hash):()=>(target as HTMLElement).click());
    };
    // The router cannot block "back", so a copy of this page is added to the
    // history: going back lands on the same page, and we can ask first.
    if(!history.state?.guard)history.pushState({...history.state,guard:true},'');
    const back=()=>{
      if(allowed.current)return;
      history.pushState({...history.state,guard:true},'');
      proceed(()=>history.go(-2));
    };

    window.addEventListener('beforeunload',unload);
    window.addEventListener('popstate',back);
    document.addEventListener('click',click,true);
    return()=>{
      window.removeEventListener('beforeunload',unload);
      window.removeEventListener('popstate',back);
      document.removeEventListener('click',click,true);
    };
  },[dirty,navigate]);

  return {leave,stay:()=>setLeave(undefined)};
}
