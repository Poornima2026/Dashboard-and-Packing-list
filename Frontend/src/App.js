import React, { useState, useEffect } from 'react';
import { HashRouter as Router, Routes, Route, Navigate, useNavigate } from 'react-router-dom';
import CleanLoginForm from './components/Auth/CleanLoginForm';
import CleanRegistrationForm from './components/Auth/CleanRegistrationForm';
import MainLanding from './components/Reporting/components/MainLanding';
import Dashboard from './components/Reporting/components/Dashboard';
import PackingListDashboard from './components/Packing/PackingListDashboard';
import MasterDataManagement from './components/Packing/MasterDataManagement';
import PackingListFinalView from './components/Packing/PackingList/components/PackingListFinalView';
import PowerBIPortal from './components/Reporting/components/PowerBIPortal';

// Wrapper component to use navigate hook
const LoginRoute = ({ user, onLoginSuccess }) => {
  const navigate = useNavigate();
  if (user) {
    return <Navigate to="/" replace />;
  }
  return (
    <CleanLoginForm
      onLoginSuccess={onLoginSuccess}
      onSwitchToRegister={() => navigate('/register')}
    />
  );
};

const RegisterRoute = ({ user }) => {
  const navigate = useNavigate();
  if (user) {
    return <Navigate to="/" replace />;
  }
  return (
    <CleanRegistrationForm
      onRegistrationSuccess={() => navigate('/login')}
      onSwitchToLogin={() => navigate('/login')}
    />
  );
};

const App = () => {
  const [user, setUser] = useState(null);

  useEffect(() => {
    const savedUser = localStorage.getItem('user');
    const token = localStorage.getItem('token');
    if (savedUser && token) {
      setUser(JSON.parse(savedUser));
    }
  }, []);

  const handleLogin = (userData) => {
    setUser(userData);
  };

  const handleLogout = () => {
    localStorage.removeItem('user');
    localStorage.removeItem('token');
    setUser(null);
  };

  return (
    <Router>
      <Routes>
        {/* Login Route */}
        <Route
          path="/login"
          element={<LoginRoute user={user} onLoginSuccess={handleLogin} />}
        />

        {/* Registration Route */}
        <Route
          path="/register"
          element={<RegisterRoute user={user} />}
        />

        {/* Auth route redirects to login */}
        <Route path="/auth" element={<Navigate to="/login" replace />} />

        {/* Main Landing Page */}
        <Route
          path="/"
          element={
            user ? (
              <MainLanding user={user} onLogout={handleLogout} />
            ) : (
              <Navigate to="/login" replace />
            )
          }
        />

        {/* Packing List Dashboard */}
        <Route
          path="/packing-list-dashboard"
          element={
            user && (user.packing_access || user.admin_access) ? (
              <PackingListDashboard user={user} onLogout={handleLogout} />
            ) : (
              <Navigate to="/" replace />
            )
          }
        />

        {/* Reporting Dashboard */}
        <Route
          path="/reporting"
          element={
            user && (user.reporting_access || user.admin_access) ? (
              <Dashboard user={user} onLogout={handleLogout} />
            ) : (
              <Navigate to="/" replace />
            )
          }
        />

        {/* Power BI Portal */}
        <Route
          path="/power-bi"
          element={
            user ? (
              <PowerBIPortal user={user} onLogout={handleLogout} />
            ) : (
              <Navigate to="/login" replace />
            )
          }
        />

        {/* Master Data Management */}
        <Route
          path="/master-data"
          element={
            user && (user.packing_access || user.admin_access) ? (
              <MasterDataManagement user={user} onLogout={handleLogout} />
            ) : (
              <Navigate to="/" replace />
            )
          }
        />

        {/* Final Packing List */}
        <Route
          path="/packing-list-final"
          element={
            user && (user.packing_access || user.admin_access) ? (
              <PackingListFinalView />
            ) : (
              <Navigate to="/" replace />
            )
          }
        />

      </Routes>
    </Router>
  );
};

export default App;
