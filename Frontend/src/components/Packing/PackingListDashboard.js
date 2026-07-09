import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Tabs, Button, Card } from 'antd';
import { HomeOutlined } from '@ant-design/icons';
import PackingListModule from './PackingList';
import SettingsPage from './Settings/SettingsPage';
import { PORTAL_COLORS } from '../../styles/portalTheme';
import '../../styles/Dashboard.css';

const { TabPane } = Tabs;

const PackingListDashboard = ({ user, onLogout }) => {
  const navigate = useNavigate();
  const [selectedType, setSelectedType] = useState('Export');

  const handleBackToMain = () => {
    navigate('/');
  };

  return (
    <div style={{ minHeight: '100vh', background: PORTAL_COLORS.background }}>
      <header style={{
        background: PORTAL_COLORS.headerBg,
        padding: '16px 24px',
        display: 'flex',
        justifyContent: 'space-between',
        alignItems: 'center',
        boxShadow: '0 2px 8px rgba(15, 39, 68, 0.12)',
      }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '20px' }}>
          <Button
            icon={<HomeOutlined style={{ fontSize: '20px' }} />}
            onClick={handleBackToMain}
            style={{
              backgroundColor: PORTAL_COLORS.primary,
              borderColor: PORTAL_COLORS.primary,
              color: 'white',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
            }}
            shape="circle"
            size="large"
          />
          <h2 style={{ color: 'white', margin: 0, fontWeight: 600 }}>
            Packing List Dashboard
          </h2>
        </div>
        <div style={{ color: 'white', display: 'flex', alignItems: 'center', gap: '12px' }}>
          <span>
            Welcome, <strong>{user?.username || 'User'}</strong>
          </span>
        </div>
      </header>

      <div style={{ padding: '24px' }}>
        <Card style={{ borderRadius: '10px', border: `1px solid ${PORTAL_COLORS.border}` }}>
          <Tabs
            activeKey={selectedType}
            onChange={(key) => setSelectedType(key)}
            size="large"
            type="card"
          >
            <TabPane tab="Export" key="Export">
              <PackingListModule preSelectedType={selectedType} />
            </TabPane>

            <TabPane tab="Local" key="Local">
              <PackingListModule preSelectedType={selectedType} />
            </TabPane>

            <TabPane tab="Settings" key="Settings">
              <SettingsPage />
            </TabPane>
          </Tabs>
        </Card>
      </div>
    </div>
  );
};

export default PackingListDashboard;
