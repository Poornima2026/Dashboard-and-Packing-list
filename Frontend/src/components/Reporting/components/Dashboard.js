import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import Sidebar from './Sidebar';
import ReportFormWrapper from './ReportFormWrapper';
import Navbar from './Navbar';
import '../../../styles/Dashboard.css';

const Dashboard = ({ user, onLogout }) => {
  const [selectedReport, setSelectedReport] = useState('wastage');
  const navigate = useNavigate();

  const handleLogout = () => {
    onLogout(); // clear user state
    navigate('/login'); // redirect to login page
  };

  return (
    <div className="dashboard-wrapper">
      <Sidebar onSelect={setSelectedReport} />
      <div className="dashboard-main">
        <Navbar user={user} onLogout={handleLogout} />
        <div className="dashboard-content">
          <ReportFormWrapper selectedReport={selectedReport} />
        </div>
      </div>
    </div>
  );
};

export default Dashboard;
