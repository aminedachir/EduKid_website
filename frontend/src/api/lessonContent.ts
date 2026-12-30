import {api} from './client';
import type {Lesson} from './lessons';

export type Block=
  {type:'heading';level:2|3;text:string}|
  {type:'paragraph';text:string}|
  {type:'list';ordered:boolean;items:string[]};
export type ResourceKind='pdf'|'image'|'video'|'link';
export type Resource={id:number;kind:ResourceKind;name:string;url:string|null;mime_type:string|null;size:number|null};
export type LessonContent<L=Lesson>={lesson:L;blocks:Block[];resources:Resource[]};

const slow={timeout:120000}; // files take longer than the default allows

/** The content routes of one lesson, for '/teacher/lessons', '/admin/lessons' or
 *  '/child/lessons' (children only have `load` and `file`). */
export function contentApi<L=Lesson>(base:string,id:number){
  const url=`${base}/${id}`;
  const resource=(resourceId:number)=>`${url}/resources/${resourceId}`;
  return {
    load:async(signal:AbortSignal)=>(await api.get<LessonContent<L>>(`${url}/content`,{signal})).data,
    save:async(blocks:Block[])=>(await api.put<LessonContent>(`${url}/content`,{blocks})).data,
    addFile:async(name:string,file:File)=>{
      const form=new FormData();
      form.append('name',name);form.append('file',file);
      return (await api.post<LessonContent>(`${url}/resources`,form,slow)).data;
    },
    addLink:async(kind:'video'|'link',name:string,address:string)=>
      (await api.post<LessonContent>(`${url}/resources`,{kind,name,url:address})).data,
    update:async(resourceId:number,data:{name:string;url?:string})=>
      (await api.put<LessonContent>(resource(resourceId),data)).data,
    remove:async(resourceId:number)=>(await api.delete<LessonContent>(resource(resourceId))).data,
    // Files have no public address: they are fetched with the session's token.
    file:async(resourceId:number,signal?:AbortSignal)=>
      (await api.get<Blob>(`${resource(resourceId)}/file`,{...slow,responseType:'blob',signal})).data};
}
export type ContentApi=ReturnType<typeof contentApi<Lesson>>;
