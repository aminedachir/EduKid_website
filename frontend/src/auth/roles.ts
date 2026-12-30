import type {Role} from '../api/client';
export const ROLES:Record<Role,{path:string;label:string;nav:string}>={
  ADMIN:{path:'/compte/admin',label:'Administrateur',nav:'Compte administrateur'},
  HOSPITAL:{path:'/compte/hopital',label:'Hôpital',nav:'Compte hôpital'},
  TEACHER:{path:'/compte/enseignant',label:'Enseignant',nav:'Compte enseignant'},
  CHILD:{path:'/compte/enfant',label:'Élève',nav:'Mes leçons'}};
