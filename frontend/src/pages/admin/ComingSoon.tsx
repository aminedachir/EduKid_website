import {Link} from 'react-router-dom';
import Mascot from '../../components/Mascot';
import {ADMIN_HOME} from '../../components/admin/nav';

export default function ComingSoon({page,home=ADMIN_HOME,homeLabel='Retour à la vue d’ensemble'}:
  {page:{summary?:string;note?:string};home?:string;homeLabel?:string}){
  return(<section className="dots rounded-3xl border border-navy/10 bg-white px-6 py-14 text-center">
    <Mascot mood="think" className="mx-auto w-28"/>
    <h2 className="mt-5 !text-2xl">Bientôt disponible</h2>
    <p className="mx-auto mt-3 max-w-md">{page.summary} Cette page sera développée dans une prochaine phase.</p>
    {page.note&&<p className="mx-auto mt-2 max-w-md">{page.note}</p>}
    <Link to={home} className="btn mt-8">{homeLabel}</Link>
  </section>);
}
