import axios from 'axios';
import {errorMessage} from '../../pages/admin/lessons/shared';

const MESSAGES:Record<string,string>={
  not_assigned:'Vous n’êtes pas affecté à cette matière et à ce niveau.',
  unsupported_file:'Seuls les fichiers PDF, PNG, JPEG et WebP sont acceptés.',
  file_too_large:'Fichier trop volumineux : 10 Mo au maximum pour un PDF, 5 Mo pour une image.',
  too_many_resources:'Une leçon contient au maximum 20 ressources.',
  lesson_storage_full:'Les fichiers d’une leçon sont limités à 30 Mo au total.'};

export function contentError(error:unknown){
  const code=axios.isAxiosError(error)?error.response?.data?.error:undefined;
  return MESSAGES[code]??errorMessage(error);
}
