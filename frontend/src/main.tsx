import {useEffect} from 'react';
import {createRoot} from 'react-dom/client';
import {BrowserRouter,Routes,Route,Navigate,Outlet,useLocation} from 'react-router-dom';
import {MotionConfig} from 'framer-motion';
import {Navbar,Footer} from './components/Layout';
import Home from './pages/Home';
import About from './pages/About';
import Contact from './pages/Contact';
import Login from './pages/Login';
import ChildDashboard from './pages/child/Dashboard';
import ChildLesson from './pages/child/Lesson';
import AdminLayout from './components/admin/AdminLayout';
import {ADMIN_HOME,ADMIN_PAGES} from './components/admin/nav';
import Overview from './pages/admin/Overview';
import ComingSoon from './pages/admin/ComingSoon';
import Hospitals from './pages/admin/hospitals/Hospitals';
import Teachers from './pages/admin/teachers/Teachers';
import Children from './pages/admin/children/Children';
import Users from './pages/admin/users/Users';
import Subjects from './pages/admin/subjects/Subjects';
import Lessons from './pages/admin/lessons/Lessons';
import AdminLessonContent from './pages/admin/lessons/Content';
import TeacherLessonContent from './pages/teacher/lessons/Content';
import Settings from './pages/admin/settings/Settings';
import Assignments from './pages/admin/assignments/Assignments';
import HospitalTeachers from './pages/hospital/Teachers';
import HospitalAssignments from './pages/hospital/Assignments';
import TeacherAssignments from './pages/teacher/Assignments';
import TeacherLessons from './pages/teacher/lessons/Lessons';
import HospitalLayout from './components/hospital/HospitalLayout';
import {HOSPITAL_HOME,HOSPITAL_PAGES} from './components/hospital/nav';
import HospitalOverview from './pages/hospital/Overview';
import HospitalChildren from './pages/hospital/children/Children';
import HospitalChildDetails from './pages/hospital/children/ChildDetails';
import RegisterChild from './pages/hospital/children/RegisterChild';
import HospitalSettings from './pages/hospital/Settings';
import HospitalGroups from './pages/hospital/groups/Groups';
import HospitalGroupDetails from './pages/hospital/groups/GroupDetails';
import TeacherGroups from './pages/teacher/Groups';
import TeacherGroupDetails from './pages/teacher/GroupDetails';
import TeacherLayout from './components/teacher/TeacherLayout';
import {TEACHER_HOME,TEACHER_PAGES,teacherPath} from './components/teacher/nav';
import TeacherOverview from './pages/teacher/Overview';
import TeacherProfilePage from './pages/teacher/Profile';
import TeacherSettings from './pages/teacher/Settings';
import ActiveHospitalOnly from './pages/teacher/ActiveHospitalOnly';
import {AuthProvider} from './auth/AuthContext';
import ProtectedRoute from './auth/ProtectedRoute';
import {ROLES} from './auth/roles';
import './index.css';

function ScrollTop(){const {pathname}=useLocation();useEffect(()=>{window.scrollTo(0,0)},[pathname]);return null}

// Public pages share the site navbar and footer; the admin dashboard has its own layout.
const PublicLayout=()=><><a href="#contenu" className="sr-only z-30 rounded-full bg-white px-5 py-3 font-semibold text-navy focus:not-sr-only focus:fixed focus:left-4 focus:top-4">Aller au contenu</a>
<Navbar/><main id="contenu" tabIndex={-1}><Outlet/></main><Footer/></>;

createRoot(document.getElementById('root')!).render(
<BrowserRouter><MotionConfig reducedMotion="user"><AuthProvider><ScrollTop/><Routes>
<Route element={<PublicLayout/>}>
<Route path="/" element={<Home/>}/><Route path="/a-propos" element={<About/>}/>
<Route path="/contact" element={<Contact/>}/><Route path="/connexion" element={<Login/>}/>
<Route path={ROLES.CHILD.path} element={<ProtectedRoute role="CHILD"><ChildDashboard/></ProtectedRoute>}/>
<Route path={`${ROLES.CHILD.path}/lecons/:lessonId`} element={<ProtectedRoute role="CHILD"><ChildLesson/></ProtectedRoute>}/>
<Route path={`${ROLES.CHILD.path}/*`} element={<Navigate to={ROLES.CHILD.path} replace/>}/>
<Route path="*" element={<Home/>}/>
</Route>
<Route path={ADMIN_HOME} element={<ProtectedRoute role="ADMIN"><AdminLayout/></ProtectedRoute>}>
<Route index element={<Overview/>}/>
{ADMIN_PAGES.filter(page=>page.slug).map(page=><Route key={page.slug} path={page.slug} element={page.slug==='hopitaux'?<Hospitals/>:page.slug==='enseignants'?<Teachers/>:page.slug==='enfants'?<Children/>:page.slug==='utilisateurs'?<Users/>:page.slug==='matieres'?<Subjects/>:page.slug==='lecons'?<Lessons/>:page.slug==='affectations'?<Assignments/>:page.slug==='parametres'?<Settings/>:<ComingSoon page={page}/>}/>)}
<Route path="lecons/:lessonId/contenu" element={<AdminLessonContent/>}/>
<Route path="*" element={<Navigate to={ADMIN_HOME} replace/>}/>
</Route>
<Route path={HOSPITAL_HOME} element={<ProtectedRoute role="HOSPITAL"><HospitalLayout/></ProtectedRoute>}>
<Route index element={<HospitalOverview/>}/>
{HOSPITAL_PAGES.filter(page=>page.slug).map(page=><Route key={page.slug} path={page.slug} element={page.slug==='enfants'?<HospitalChildren/>:page.slug==='groupes'?<HospitalGroups/>:page.slug==='enseignants'?<HospitalTeachers/>:page.slug==='affectations'?<HospitalAssignments/>:page.slug==='parametres'?<HospitalSettings/>:<ComingSoon page={page} home={HOSPITAL_HOME} homeLabel="Retour au tableau de bord"/>}/>)}
<Route path="groupes/:groupId" element={<HospitalGroupDetails/>}/>
<Route path="enfants/nouveau" element={<RegisterChild/>}/>
<Route path="enfants/:childId" element={<HospitalChildDetails/>}/>
<Route path="*" element={<Navigate to={HOSPITAL_HOME} replace/>}/>
</Route>
<Route path={TEACHER_HOME} element={<ProtectedRoute role="TEACHER"><TeacherLayout/></ProtectedRoute>}>
<Route index element={<TeacherOverview/>}/>
{TEACHER_PAGES.filter(page=>page.slug).map(page=><Route key={page.slug} path={page.slug} element={page.slug==='profil'?<TeacherProfilePage/>:page.slug==='parametres'?<TeacherSettings/>:page.slug==='matieres'?<ActiveHospitalOnly><TeacherAssignments/></ActiveHospitalOnly>:page.slug==='groupes'?<ActiveHospitalOnly><TeacherGroups/></ActiveHospitalOnly>:page.slug==='lecons'?<ActiveHospitalOnly><TeacherLessons/></ActiveHospitalOnly>:<ActiveHospitalOnly><ComingSoon page={page} home={teacherPath('')} homeLabel="Retour au tableau de bord"/></ActiveHospitalOnly>}/>)}
<Route path="groupes/:groupId" element={<ActiveHospitalOnly><TeacherGroupDetails/></ActiveHospitalOnly>}/>
<Route path="lecons/:lessonId/contenu" element={<ActiveHospitalOnly><TeacherLessonContent/></ActiveHospitalOnly>}/>
<Route path="*" element={<Navigate to={TEACHER_HOME} replace/>}/>
</Route>
</Routes></AuthProvider></MotionConfig></BrowserRouter>);
