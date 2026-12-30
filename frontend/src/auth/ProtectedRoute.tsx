import type {ReactNode} from 'react';
import {Navigate} from 'react-router-dom';
import type {Role} from '../api/client';
import {useAuth} from './AuthContext';
import {ROLES} from './roles';

// This guards navigation only. The server checks permissions on every request.
export default function ProtectedRoute({role,children}:{role:Role;children:ReactNode}){
  const {status,user,restore}=useAuth();
  if(status==='loading')return <p role="status" className="section wrap text-center">Chargement…</p>;
  if(status==='unreachable')return(<div className="section wrap text-center"><p role="alert">Serveur injoignable.</p>
    <button className="btn mt-5" onClick={()=>void restore()}>Réessayer</button></div>);
  if(!user)return <Navigate to="/connexion" replace/>;
  if(user.role!==role)return <Navigate to={ROLES[user.role].path} replace/>;
  return <>{children}</>;
}
