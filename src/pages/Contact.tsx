import {FormEvent,useState} from 'react';
export default function Contact(){
  const [done,setDone]=useState(false);
  const send=(e:FormEvent)=>{e.preventDefault();setDone(true)};
  return(<div className="section wrap max-w-2xl"><h1>Contactez-nous</h1><p className="mt-4">Présentez-nous votre établissement ou votre question.</p>
  <form onSubmit={send} className="mt-8 grid gap-4">
    <label>Nom complet<input required autoComplete="name" className="field"/></label>
    <label>Adresse e-mail<input required type="email" autoComplete="email" className="field"/></label>
    <label>Vous êtes<select className="field"><option>Un hôpital ou une institution</option><option>Un enseignant</option><option>Un parent</option><option>Autre</option></select></label>
    <label>Message<textarea required rows={5} className="field"/></label>
    <button className="btn">Envoyer le message</button>
    {done&&<p role="status" className="rounded-xl bg-navy-soft p-4">L’envoi n’est pas encore activé : votre message n’a pas été transmis.</p>}
  </form></div>);
}
