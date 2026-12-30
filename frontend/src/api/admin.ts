import {api} from './client';

export type Statistics={
  totals:{hospitals:number;children:number;teachers:number;users:number};
  accounts:{active:number;inactive:number};
  children_by_hospital:{hospital_id:number;institution_name:string;children:number}[];
  children_by_grade:{school_cycle:import('./children').Cycle;grade:number;children:number}[];
};

export async function fetchStatistics(signal?:AbortSignal){
  return (await api.get<Statistics>('/admin/statistics',{signal})).data;
}
