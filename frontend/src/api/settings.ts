import {api} from './client';
import type {User} from './client';

export type Profile=User&{created_at:string};
export type Platform={platform_name:string;description:string|null;contact_email:string|null;contact_phone:string|null};
export type Appearance={reduce_motion:boolean};
export type Health={status:string;database:string};

const get=async<T,>(url:string,signal?:AbortSignal)=>(await api.get<T>(url,{signal})).data;
const put=async<T,>(url:string,body:unknown)=>(await api.put<T>(url,body)).data;

export const getProfile=(signal:AbortSignal)=>get<Profile>('/admin/profile',signal);
export const updateProfile=(full_name:string)=>put<Profile>('/admin/profile',{full_name});
export const getPlatform=(signal:AbortSignal)=>get<Platform>('/admin/settings/platform',signal);
export const updatePlatform=(body:Platform)=>put<Platform>('/admin/settings/platform',body);
export const getAppearance=(signal?:AbortSignal)=>get<Appearance>('/admin/settings/appearance',signal);
export const updateAppearance=(body:Appearance)=>put<Appearance>('/admin/settings/appearance',body);
export const getHealth=(signal:AbortSignal)=>get<Health>('/health',signal);
