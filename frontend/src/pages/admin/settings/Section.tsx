import {ReactNode,useCallback,useEffect,useState} from 'react';
import {errorMessage} from '../hospitals/errors';
import {secondaryButton} from '../../../components/admin/Modal';

const panel='rounded-[1.5rem] border border-navy/10 bg-white p-5 shadow-sm shadow-navy/10 md:p-6';

/** A titled card that loads its own data, with loading, error and retry states. */
export default function Section<T>({title,load,children}:{title:string;load:(signal:AbortSignal)=>Promise<T>;
  children:(data:T,setData:(data:T)=>void)=>ReactNode}){
  const [data,setData]=useState<T>();
  const [failure,setFailure]=useState('');
  const [version,setVersion]=useState(0);
  const retry=useCallback(()=>setVersion(v=>v+1),[]);

  useEffect(()=>{
    const controller=new AbortController();
    setFailure('');setData(undefined);
    load(controller.signal)
      .then(result=>{if(!controller.signal.aborted)setData(result)})
      .catch(error=>{if(!controller.signal.aborted)setFailure(errorMessage(error))});
    return()=>controller.abort();
  },[load,version]);

  return(<section aria-label={title} className={panel}>
    <h2 className="!text-xl">{title}</h2>
    {failure?<div role="alert" className="mt-4">
        <p className="text-red-700">Impossible de charger cette section. {failure}</p>
        <button type="button" className={`${secondaryButton} mt-3`} onClick={retry}>Réessayer</button></div>
      :data===undefined?<p role="status" className="mt-4 animate-pulse">Chargement…</p>
      :<div className="mt-4">{children(data,setData)}</div>}
  </section>);
}
