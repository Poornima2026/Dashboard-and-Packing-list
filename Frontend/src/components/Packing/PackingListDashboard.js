import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Tabs, Button, Card } from 'antd';
import { HomeOutlined } from '@ant-design/icons';
import PackingListModule from './PackingList';
import SettingsPage from './Settings/SettingsPage';
import '../../styles/Dashboard.css';

const { TabPane } = Tabs;

const PackingListDashboard = ({ user, onLogout }) => {
  const navigate = useNavigate();
  const [selectedType, setSelectedType] = useState('Export');
  const [selectedDepartment, setSelectedDepartment] = useState('PFL');

  // Only PFL department is accessible
  const departments = [
    { key: 'PFL', label: '01. PFL' },
    // Other departments hidden as per requirement
    // { key: 'HT', label: '02. HT' },
    // { key: 'Thermal', label: '03. Thermal' },
    // { key: 'RFID', label: '04. RFID' },
    // { key: 'Offset', label: '05. Offset' },
  ];

  const handleBackToMain = () => {
    navigate('/');
  };

  return (
    <div style={{ minHeight: '100vh', background: '#f0f2f5' }}>
      {/* Header */}
      <div style={{
        background: '#001529',
        padding: '16px 24px',
        display: 'flex',
        justifyContent: 'space-between',
        alignItems: 'center',
        boxShadow: '0 2px 8px rgba(0,0,0,0.15)'
      }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '20px' }}>
          <Button
            icon={<HomeOutlined style={{ fontSize: '20px' }} />}
            onClick={handleBackToMain}
            style={{
              backgroundColor: '#1890ff',
              borderColor: '#1890ff',
              color: 'white',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center'
            }}
            shape="circle"
            size="large"
          />
          <h2 style={{ color: 'white', margin: 0 }}>
            📦 Packing List Dashboard
          </h2>
        </div>
        <div style={{ color: 'white', display: 'flex', alignItems: 'center', gap: '12px' }}>
          <span>
            Welcome, <strong>{user?.username || 'User'}</strong>
          </span>
        </div>
      </div>

      {/* Main Content */}
      <div style={{ padding: '24px' }}>
        <Card>
          {/* Type Tabs: Import / Local */}
          <Tabs
            activeKey={selectedType}
            onChange={(key) => setSelectedType(key)}
            size="large"
            type="card"
          >
            <TabPane tab="📤 Export" key="Export">
              {/* Department Tabs */}
              <Tabs
                activeKey={selectedDepartment}
                onChange={(key) => setSelectedDepartment(key)}
                tabPosition="left"
                style={{ minHeight: '500px' }}
              >
                {departments.map((dept) => (
                  <TabPane tab={dept.label} key={dept.key}>
                    <PackingListModule
                      preSelectedType={selectedType}
                      preSelectedDepartment={dept.key}
                    />
                  </TabPane>
                ))}
              </Tabs>
            </TabPane>

            <TabPane tab="🏠 Local" key="Local">
              {/* Department Tabs */}
              <Tabs
                activeKey={selectedDepartment}
                onChange={(key) => setSelectedDepartment(key)}
                tabPosition="left"
                style={{ minHeight: '500px' }}
              >
                {departments.map((dept) => (
                  <TabPane tab={dept.label} key={dept.key}>
                    <PackingListModule
                      preSelectedType={selectedType}
                      preSelectedDepartment={dept.key}
                    />
                  </TabPane>
                ))}
              </Tabs>
            </TabPane>

            <TabPane tab="⚙️ Settings" key="Settings">
              <SettingsPage />
            </TabPane>
          </Tabs>
        </Card>
      </div>
    </div>
  );
};

export default PackingListDashboard;
