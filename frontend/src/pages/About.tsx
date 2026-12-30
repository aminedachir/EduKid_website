import {AlertCircle,Target,Eye} from 'lucide-react';
import Cards from '../components/Cards';
export default function About(){return(<div className="section wrap"><h1>À propos d’EduKid</h1>
<p className="mt-5 max-w-2xl text-lg">Un projet éducatif pensé pour les enfants hospitalisés en Algérie.</p>
<Cards items={[[AlertCircle,'Le problème','Une hospitalisation éloigne l’enfant de sa classe. Les leçons manquées s’accumulent et le retour devient plus difficile.'],[Target,'Notre mission','Permettre à chaque enfant hospitalisé de poursuivre son apprentissage, du primaire au lycée, à commencer par le français.'],[Eye,'Notre vision','Que l’école suive l’enfant partout, avec des contenus fidèles au programme algérien et adaptés à sa santé.']]}/></div>)}
