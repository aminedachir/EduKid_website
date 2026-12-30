import {api} from './client';
import type {User} from './client';
import type {StatusFilter} from './hospitals';

// No create or update here: children are registered by their hospital.
export type Child={id:number;school_cycle:Cycle;school_grade:number;date_of_birth:string|null;hospital_id:number;
  hospital:{id:number;institution_name:string};
  user:User&{username:string;created_at:string}};
export type ChildList={items:Child[];page:number;per_page:number;total:number};
export type ChildQuery={q:string;status:StatusFilter;hospital:string;level:string;page:number};

export const PER_PAGE=20;
export type Cycle='PRIMAIRE'|'CEM'|'LYCEE';
export const CYCLES:{value:Cycle;label:string;code:string;years:number;suffix:string}[]=[
  {value:'PRIMAIRE',label:'Primaire',code:'AP',years:5,suffix:'primaire'},
  {value:'CEM',label:'CEM',code:'AM',years:4,suffix:'moyenne'},
  {value:'LYCEE',label:'Lycée',code:'AS',years:3,suffix:'secondaire'}];
const cycleOf=(value:Cycle)=>CYCLES.find(cycle=>cycle.value===value)!;
export const yearsOf=(value:Cycle)=>Array.from({length:cycleOf(value).years},(_,index)=>index+1);
export const levelCode=(cycle:Cycle,grade:number)=>`${grade}${cycleOf(cycle).code}`;
export const levelLabel=(cycle:Cycle,grade:number)=>
  `${levelCode(cycle,grade)} — ${grade}${grade===1?'re':'e'} année ${cycleOf(cycle).suffix}`;
export const LEVELS=CYCLES.flatMap(({value})=>yearsOf(value).map(grade=>({cycle:value,grade,code:levelCode(value,grade)})));
/** The query parameters for a level code such as "3AM" ('' means every level). */
export function levelParams(code:string){
  const level=LEVELS.find(item=>item.code===code);
  return {cycle:level?.cycle,grade:level?.grade};
}
const URL='/admin/children';

export async function listChildren({q,status,hospital,level,page}:ChildQuery,signal:AbortSignal){
  const params={page,per_page:PER_PAGE,q:q||undefined,status:status==='all'?undefined:status,
    hospital_id:hospital||undefined,...levelParams(level)};
  return (await api.get<ChildList>(URL,{params,signal})).data;
}
export async function getChild(id:number,signal:AbortSignal){
  return (await api.get<Child>(`${URL}/${id}`,{signal})).data;
}
export async function setChildStatus(id:number,isActive:boolean){
  return (await api.patch<Child>(`${URL}/${id}/status`,{is_active:isActive})).data;
}
