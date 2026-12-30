import {BookMarked,LayoutDashboard,NotebookText,Settings,UserRound,UsersRound} from 'lucide-react';
import {ROLES} from '../../auth/roles';

export const TEACHER_HOME=ROLES.TEACHER.path;
export const teacherPath=(slug:string)=>slug?`${TEACHER_HOME}/${slug}`:TEACHER_HOME;

// slug is the path under TEACHER_HOME ('' is the overview).
export const TEACHER_PAGES=[
  {slug:'',label:'Tableau de bord',icon:LayoutDashboard,summary:''},
  {slug:'groupes',label:'Mes groupes',icon:UsersRound,summary:'Consulter vos groupes et leurs élèves.'},
  {slug:'matieres',label:'Mes matières',icon:BookMarked,summary:'Consulter vos matières et niveaux.'},
  {slug:'lecons',label:'Mes leçons',icon:NotebookText,summary:'Créer et organiser vos leçons.'},
  {slug:'profil',label:'Mon profil',icon:UserRound,summary:'Consulter vos informations et votre établissement.'},
  {slug:'parametres',label:'Paramètres',icon:Settings,summary:'Mettre à jour vos informations personnelles.'}];
