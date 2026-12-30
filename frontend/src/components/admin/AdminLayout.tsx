import {useEffect,useState} from 'react';
import {Outlet} from 'react-router-dom';
import {MotionConfig} from 'framer-motion';
import {getAppearance} from '../../api/settings';
import DashboardShell from '../dashboard/DashboardShell';
import Notifications from './Notifications';
import {ADMIN_PAGES,adminPath} from './nav';

const ITEMS=ADMIN_PAGES.map(page=>({to:adminPath(page.slug),label:page.label,icon:page.icon}));

export default function AdminLayout(){
  const [reduceMotion,setReduceMotion]=useState(false);

  useEffect(()=>{ // the saved display preference; the default applies if it cannot be read
    const controller=new AbortController();
    getAppearance(controller.signal).then(a=>{if(!controller.signal.aborted)setReduceMotion(a.reduce_motion)}).catch(()=>{});
    return()=>controller.abort();
  },[]);

  return(<MotionConfig reducedMotion={reduceMotion?'always':'user'}>
    <DashboardShell items={ITEMS} label="Administration" menuLabel="Menu d’administration" fallbackTitle="Administration"
      className={reduceMotion?'reduce-motion ':''} actions={<Notifications/>}>
      <Outlet context={{setReduceMotion}}/>
    </DashboardShell>
  </MotionConfig>);
}
