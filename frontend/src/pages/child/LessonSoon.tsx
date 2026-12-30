import {Link} from 'react-router-dom';
import {ArrowLeft} from 'lucide-react';
import {ROLES} from '../../auth/roles';
import Mascot from '../../components/Mascot';

// Holds the place of the lesson page until its content is built (Phase 8.3).
export default function LessonSoon(){
  return(<div className="section bg-navy-soft"><div className="mx-auto max-w-md px-5"><div className="rounded-3xl border border-navy/10 bg-white p-7 text-center">
    <Mascot className="mx-auto w-28"/>
    <h1 className="mt-4 !text-3xl">Bientôt disponible</h1>
    <p className="mt-3">La lecture des leçons arrive très bientôt.</p>
    <Link to={ROLES.CHILD.path} className="btn mt-7 gap-2"><ArrowLeft aria-hidden size={20}/>Retour à mes leçons</Link>
  </div></div></div>);
}
