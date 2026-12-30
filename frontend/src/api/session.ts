// Access token: memory only. Refresh token: sessionStorage (cleared with the tab).
const KEY='edukid.refresh';
let access:string|null=null;
let generation=0; // changes whenever a session starts or ends
const listeners=new Set<()=>void>();

export const getAccess=()=>access;
export const setAccess=(token:string)=>{access=token};
export const getGeneration=()=>generation;
export function getRefresh():string|null{try{return sessionStorage.getItem(KEY)}catch{return null}}

export function startSession(accessToken:string,refreshToken:string){
  generation++;access=accessToken;
  try{sessionStorage.setItem(KEY,refreshToken)}catch{/* storage blocked: the session ends on reload */}
}
export function endSession(){
  generation++;access=null;
  try{sessionStorage.removeItem(KEY)}catch{/* nothing stored */}
  listeners.forEach(notify=>notify());
}
export function onSessionEnd(listener:()=>void){listeners.add(listener);return()=>{listeners.delete(listener)}}
