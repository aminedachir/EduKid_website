import axios from 'axios';

export const errorCode=(error:unknown):string|undefined=>
  axios.isAxiosError(error)?(error.response?.data as {error?:string}|undefined)?.error:undefined;

export function errorMessage(error:unknown){
  const status=axios.isAxiosError(error)?error.response?.status:undefined;
  if(status===404)return 'Cet hôpital n’existe plus.';
  if(status===400)return 'Le serveur a refusé ces informations. Vérifiez les champs.';
  if(status===409)return 'Ces informations entrent en conflit avec un compte existant.';
  if(!status)return 'Serveur injoignable. Vérifiez la connexion, puis réessayez.';
  return 'Action impossible pour le moment. Réessayez.';
}
