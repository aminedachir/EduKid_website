import axios from 'axios';
import {Archive,ArchiveRestore,LucideIcon,Send,Undo2} from 'lucide-react';
import type {Lesson,LessonAction,LessonStatus} from '../../../api/lessons';

export const STATUS:Record<LessonStatus,{label:string;plural:string;badge:string;dot:string}>={
  draft:{label:'Brouillon',plural:'Brouillons',badge:'bg-navy-soft text-navy',dot:'bg-navy'},
  published:{label:'Publiée',plural:'Publiées',badge:'bg-leaf-soft text-leaf-dark',dot:'bg-leaf'},
  archived:{label:'Archivée',plural:'Archivées',badge:'bg-slate-100 text-slate-600',dot:'bg-slate-400'}};

export function StatusBadge({status}:{status:LessonStatus}){
  const {label,badge,dot}=STATUS[status];
  return(<span className={`inline-flex items-center gap-1.5 whitespace-nowrap rounded-full px-3 py-1 text-sm font-semibold ${badge}`}>
    <span aria-hidden className={`h-2 w-2 rounded-full ${dot}`}/>{label}</span>);
}

export const ACTIONS:Record<LessonAction,{label:string;icon:LucideIcon;title:string;explain:string;done:string}>={
  publish:{label:'Publier',icon:Send,title:'Publier cette leçon ?',done:'publiée',
    explain:'L’enseignant doit pouvoir enseigner la matière à ce niveau.'},
  unpublish:{label:'Remettre en brouillon',icon:Undo2,title:'Remettre en brouillon ?',done:'remise en brouillon',
    explain:'La leçon ne sera plus publiée. Vous pourrez la publier de nouveau.'},
  archive:{label:'Archiver',icon:Archive,title:'Archiver cette leçon ?',done:'archivée',
    explain:'Une leçon archivée ne peut plus être modifiée. Rien n’est supprimé : vous pourrez la restaurer.'},
  restore:{label:'Restaurer',icon:ArchiveRestore,title:'Restaurer cette leçon ?',done:'restaurée en brouillon',
    explain:'La leçon reviendra à l’état de brouillon, même si elle avait été publiée.'}};

export const actionsFor=({status}:Lesson):LessonAction[]=>
  status==='draft'?['publish','archive']:status==='published'?['unpublish','archive']:['restore'];

const MESSAGES:Record<string,string>={
  not_assigned:'L’enseignant ne peut pas enseigner cette matière à ce niveau.',
  format_conflict:'Le contenu ne correspond pas au format de la leçon. Retirez d’abord le contenu de l’autre format.',
  content_missing:'Une leçon publiée doit contenir son texte, son PDF ou sa vidéo, selon son format.',
  invalid_teacher:'Cet enseignant n’existe plus.',
  teacher_inactive:'Le compte de l’enseignant est désactivé.',
  hospital_inactive:'L’enseignant doit être rattaché à un hôpital actif.',
  invalid_subject:'Cette matière n’existe plus ou est désactivée.',
  level_unsupported:'Cette matière n’est pas enseignée à ce niveau.',
  lesson_archived:'Cette leçon est archivée. Restaurez-la d’abord.',
  lesson_not_archived:'Cette leçon n’est plus archivée. Actualisez la liste.',
  not_found:'Cette leçon n’existe plus.'};

export function errorMessage(error:unknown){
  if(!axios.isAxiosError(error)||!error.response)return 'Serveur injoignable. Vérifiez la connexion, puis réessayez.';
  const {status,data}=error.response;
  return MESSAGES[data?.error]??(status===400?'Le serveur a refusé ces informations. Vérifiez les champs.'
    :'Action impossible pour le moment. Réessayez.');
}

// The API sends UTC timestamps; show them in the reader's own time zone.
export const formatDay=(iso:string)=>new Date(iso).toLocaleDateString('fr-FR');
