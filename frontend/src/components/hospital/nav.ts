import {Baby,BookMarked,Building2,GraduationCap,LayoutDashboard,Settings,UsersRound} from 'lucide-react';
import {ROLES} from '../../auth/roles';

export const HOSPITAL_HOME=ROLES.HOSPITAL.path;
export const hospitalPath=(slug:string)=>slug?`${HOSPITAL_HOME}/${slug}`:HOSPITAL_HOME;

// slug is the path under HOSPITAL_HOME ('' is the overview).
export const HOSPITAL_PAGES=[
  {slug:'',label:'Tableau de bord',icon:LayoutDashboard,summary:''},
  {slug:'enfants',label:'Enfants',icon:Baby,summary:'Inscrire les enfants et suivre leurs comptes.'},
  {slug:'enseignants',label:'Enseignants',icon:GraduationCap,summary:'Consulter vos enseignants et leurs matières.'},
  {slug:'groupes',label:'Groupes',icon:UsersRound,summary:'Organiser les groupes et leurs enseignants.'},
  {slug:'affectations',label:'Matières',icon:BookMarked,summary:'Consulter les matières de vos enseignants.'},
  {slug:'etablissement',label:'Mon établissement',icon:Building2,summary:'Consulter les informations de votre établissement.'},
  {slug:'parametres',label:'Paramètres',icon:Settings,summary:'Mettre à jour les informations de votre compte.'}];
