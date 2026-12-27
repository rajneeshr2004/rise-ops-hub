import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import './index.css';
import App from './App.jsx';
import StudentApplication from './StudentApplication.jsx';
import AuthGate from './AuthGate.jsx';
import PublicHome from './PublicHome.jsx';

const currentPath = window.location.pathname.replace(/\/+$/, '') || '/';

const isStudentApplicationRoute = currentPath === '/apply';
const isAdminRoute = currentPath === '/admin';

createRoot(document.getElementById('root')).render(
  <StrictMode>
    {isStudentApplicationRoute ? (
      <StudentApplication />
    ) : isAdminRoute ? (
      <AuthGate>
        <App />
      </AuthGate>
    ) : (
      <PublicHome />
    )}
  </StrictMode>,
);
