import axios,{AxiosError,InternalAxiosRequestConfig} from 'axios';
import {endSession,getAccess,getGeneration,getRefresh,setAccess,startSession} from './session';

export type Role='ADMIN'|'HOSPITAL'|'TEACHER'|'CHILD';
export type User={id:number;full_name:string;email:string|null;username:string|null;role:Role;is_active:boolean};

const options={baseURL:import.meta.env.VITE_API_URL||'/api/v1',timeout:15000};
const plain=axios.create(options);      // no interceptors: login, refresh, logout
export const api=axios.create(options); // authenticated requests

type Tracked=InternalAxiosRequestConfig&{retried?:boolean;generation?:number};
const bearer=(token:string)=>({headers:{Authorization:`Bearer ${token}`}});
const unauthorized=(error:unknown)=>axios.isAxiosError(error)&&error.response?.status===401;

// One refresh at a time: requests that fail together share the same promise.
let pending:{generation:number;promise:Promise<void>}|null=null;

function refreshAccess():Promise<void>{
  const generation=getGeneration();
  if(pending?.generation===generation)return pending.promise;
  const token=getRefresh();
  if(!token){endSession();return Promise.reject(new Error('No session'))}
  const promise=plain.post<{access_token:string}>('/auth/refresh',null,bearer(token))
    .then(({data})=>{
      if(generation!==getGeneration())throw new Error('Session changed'); // logged out meanwhile
      setAccess(data.access_token);
    })
    .catch(error=>{
      // Only a refusal ends the session; a network or server error keeps it.
      if(unauthorized(error)&&generation===getGeneration())endSession();
      throw error;
    })
    .finally(()=>{if(pending?.promise===promise)pending=null});
  pending={generation,promise};
  return promise;
}

api.interceptors.request.use((config:Tracked)=>{
  config.generation??=getGeneration();
  // A request from an earlier session is never sent with a newer session's token.
  if(config.generation!==getGeneration())throw new axios.CanceledError('Session changed');
  const token=getAccess();
  if(token)config.headers.Authorization=`Bearer ${token}`;
  return config;
});

api.interceptors.response.use(undefined,async(error:AxiosError)=>{
  const config=error.config as Tracked|undefined;
  if(!config||!unauthorized(error)||config.generation!==getGeneration())throw error;
  if(config.retried){endSession();throw error} // at most one retry per request
  config.retried=true;
  const sent=config.headers.Authorization;
  // If another request already renewed the token, just resend with it.
  if(!getAccess()||sent===`Bearer ${getAccess()}`)await refreshAccess();
  return api(config);
});

export async function fetchMe(){return (await api.get<User>('/auth/me')).data}

export async function loginRequest(identifier:string,password:string):Promise<User>{
  const value=identifier.trim();
  // Usernames cannot contain "@", so it tells adults and children apart.
  const body=value.includes('@')?{email:value,password}:{username:value,password};
  const {data}=await plain.post<{access_token:string;refresh_token:string}>('/auth/login',body);
  startSession(data.access_token,data.refresh_token);
  try{return await fetchMe()}catch(error){endSession();throw error}
}

export async function logoutRequest(){
  const token=getRefresh()??getAccess();
  endSession(); // this device is signed out even if the server cannot be reached
  if(token)await plain.post('/auth/logout',null,bearer(token)).catch(()=>{});
}
