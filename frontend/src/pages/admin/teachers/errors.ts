import axios from 'axios';
import {errorMessage as accountError} from '../hospitals/errors';
export {errorCode} from '../hospitals/errors';

export const errorMessage=(error:unknown)=>
  axios.isAxiosError(error)&&error.response?.status===404?'Ce compte enseignant n’existe plus.':accountError(error);
