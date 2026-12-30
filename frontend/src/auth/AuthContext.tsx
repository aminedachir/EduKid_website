import {createContext,ReactNode,useCallback,useContext,useEffect,useState} from 'react';
import {fetchMe,loginRequest,logoutRequest,User} from '../api/client';
import {getRefresh,onSessionEnd} from '../api/session';

type Status='loading'|'anonymous'|'authenticated'|'unreachable';
type Auth={status:Status;user:User|null;login:(identifier:string,password:string)=>Promise<User>;
  logout:()=>Promise<void>;restore:()=>Promise<void>;refreshUser:()=>Promise<void>};
const Context=createContext<Auth|null>(null);

export function AuthProvider({children}:{children:ReactNode}){
  const [user,setUser]=useState<User|null>(null);
  const [status,setStatus]=useState<Status>(()=>getRefresh()?'loading':'anonymous');

  // After a reload only the refresh token remains: ask the server who we are.
  const restore=useCallback(async()=>{
    if(!getRefresh()){setStatus('anonymous');return}
    setStatus('loading');
    try{setUser(await fetchMe());setStatus('authenticated')}
    catch{setStatus(getRefresh()?'unreachable':'anonymous')}
  },[]);

  useEffect(()=>{
    const stop=onSessionEnd(()=>{setUser(null);setStatus('anonymous')});
    void restore();
    return stop;
  },[restore]);

  const login=useCallback(async(identifier:string,password:string)=>{
    const me=await loginRequest(identifier,password);
    setUser(me);setStatus('authenticated');
    return me;
  },[]);

  // Re-reads the signed-in account after a profile change, without touching the session.
  const refreshUser=useCallback(async()=>{setUser(await fetchMe())},[]);

  return <Context.Provider value={{status,user,login,logout:logoutRequest,restore,refreshUser}}>{children}</Context.Provider>;
}

export function useAuth(){
  const auth=useContext(Context);
  if(!auth)throw new Error('useAuth needs an AuthProvider');
  return auth;
}
