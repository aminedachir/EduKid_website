import axios from 'axios';

export function errorMessage(error:unknown){
  const status=axios.isAxiosError(error)?error.response?.status:undefined;
  if(status===404)return 'Cette matière n’existe plus.';
  if(status===400)return 'Le serveur a refusé ces informations. Vérifiez les champs.';
  if(status===409)return 'Ces informations entrent en conflit avec une matière existante.';
  if(!status)return 'Serveur injoignable. Vérifiez la connexion, puis réessayez.';
  return 'Action impossible pour le moment. Réessayez.';
}
