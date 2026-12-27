import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import './index.css';
import App from './App.jsx';
import StudentApplication from './StudentApplication.jsx';
import AuthGate from './AuthGate.jsx';

const currentPath = window.location.pathname.replace(/\/+$/, '') || '/';
const isStudentApplicationRoute = currentPath === '/apply';

createRoot(document.getElementById('root')).render(
  <StrictMode>
    {isStudentApplicationRoute ? (
      <StudentApplication />
    ) : (
      <AuthGate>
        <App />
      </AuthGate>
    )}
  </StrictMode>,
);
