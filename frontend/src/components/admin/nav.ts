import {Baby,BookMarked,BookOpen,GraduationCap,Hospital,LayoutDashboard,LucideIcon,NotebookText,Settings,Users} from 'lucide-react';
import {ROLES} from '../../auth/roles';

export const ADMIN_HOME=ROLES.ADMIN.path;

export type AdminPage={
  slug:string;          // path under ADMIN_HOME ('' is the overview)
  label:string;         // menu entry and page title
  icon:LucideIcon;
  summary?:string;      // what the page will do, shown until it is built
  note?:string;
};

export const ADMIN_PAGES:AdminPage[]=[
  {slug:'',label:'Vue d’ensemble',icon:LayoutDashboard},
  {slug:'hopitaux',label:'Hôpitaux',icon:Hospital,summary:'Créer, modifier et activer les comptes des hôpitaux partenaires.'},
  {slug:'enseignants',label:'Enseignants',icon:GraduationCap,summary:'Créer, modifier et activer les comptes des enseignants.'},
  {slug:'enfants',label:'Enfants',icon:Baby,summary:'Consulter et mettre à jour les comptes des élèves.',note:'Les enfants sont inscrits par leur hôpital.'},
  {slug:'matieres',label:'Matières',icon:BookOpen,summary:'Gérer les matières scolaires et leurs niveaux.'},
  {slug:'affectations',label:'Affectations',icon:BookMarked,summary:'Affecter des matières et des niveaux aux enseignants.'},
  {slug:'lecons',label:'Leçons',icon:NotebookText,summary:'Superviser les leçons rédigées par les enseignants.'},
  {slug:'utilisateurs',label:'Utilisateurs',icon:Users,summary:'Voir tous les comptes et activer ou désactiver un accès.'},
  {slug:'parametres',label:'Paramètres',icon:Settings,summary:'Régler les préférences de la plateforme.'}];

export const adminPath=(slug:string)=>slug?`${ADMIN_HOME}/${slug}`:ADMIN_HOME;
