import {errorCode,errorMessage as accountError} from '../hospitals/errors';
import axios from 'axios';

export function errorMessage(error:unknown){
  if(errorCode(error)==='own_account')return 'Vous ne pouvez pas modifier l’état de votre propre compte.';
  if(axios.isAxiosError(error)&&error.response?.status===404)return 'Ce compte n’existe plus.';
  return accountError(error);
}
