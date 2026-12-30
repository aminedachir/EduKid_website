import {secondaryButton} from '../admin/Modal';

export default function Pager({page,total,perPage,busy,onPage}:{page:number;total:number;perPage:number;busy:boolean;onPage:(page:number)=>void}){
  const pages=Math.max(1,Math.ceil(total/perPage));
  if(pages<2&&page<2)return null;
  return(<nav aria-label="Pagination" className="flex flex-wrap items-center justify-center gap-3">
    <button type="button" className={secondaryButton} disabled={page<=1||busy} onClick={()=>onPage(page-1)}>Précédent</button>
    <span className="text-sm">Page {page} sur {pages}</span>
    <button type="button" className={secondaryButton} disabled={page>=pages||busy} onClick={()=>onPage(page+1)}>Suivant</button>
  </nav>);
}
