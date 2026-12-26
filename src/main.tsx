import {useEffect} from 'react';
import {createRoot} from 'react-dom/client';
import {BrowserRouter,Routes,Route,useLocation} from 'react-router-dom';
import {MotionConfig} from 'framer-motion';
import {Navbar,Footer} from './components/Layout';
import Home from './pages/Home';
import About from './pages/About';
import Contact from './pages/Contact';
import Login from './pages/Login';
import './index.css';

function ScrollTop(){const {pathname}=useLocation();useEffect(()=>window.scrollTo(0,0),[pathname]);return null}

createRoot(document.getElementById('root')!).render(
<BrowserRouter><MotionConfig reducedMotion="user"><ScrollTop/><Navbar/><main><Routes>
<Route path="/" element={<Home/>}/><Route path="/a-propos" element={<About/>}/>
<Route path="/contact" element={<Contact/>}/><Route path="/connexion" element={<Login/>}/>
<Route path="*" element={<Home/>}/>
</Routes></main><Footer/></MotionConfig></BrowserRouter>);
