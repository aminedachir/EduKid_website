import {api} from './client';

// The server alone decides which lessons a child sees: nothing is filtered here.
export type ProgressStatus='NOT_STARTED'|'IN_PROGRESS'|'COMPLETED';
export type ChildLesson={id:number;title:string;description:string|null;display_order:number;
  progress_status:ProgressStatus;subject:{id:number;name:string}};
export type ProgressSummary={total:number;completed:number;in_progress:number;not_started:number;percentage:number};
export type ChildLessonList={items:ChildLesson[];page:number;per_page:number;total:number};

export const CHILD_PER_PAGE=12;

export async function listChildLessons(page:number,signal:AbortSignal){
  return (await api.get<ChildLessonList>('/child/lessons',{params:{page,per_page:CHILD_PER_PAGE},signal})).data;
}

export async function getProgressSummary(signal:AbortSignal){
  return (await api.get<ProgressSummary>('/child/progress/summary',{signal})).data;
}
export async function completeLesson(id:number){
  await api.post(`/child/lessons/${id}/complete`);
}
