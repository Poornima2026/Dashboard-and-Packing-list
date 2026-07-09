import React from 'react';
import { useNavigate } from 'react-router-dom';
import { Button, Typography } from 'antd';
import {
  ArrowLeftOutlined,
  DashboardOutlined,
  LogoutOutlined,
} from '@ant-design/icons';
import { PORTAL_COLORS, portalPageStyle } from '../../../styles/portalTheme';

const { Text } = Typography;

const POWER_BI_EMBED_URL =
  process.env.REACT_APP_POWER_BI_URL ||
  'https://app.powerbi.com/reportEmbed?reportId=6cb79872-6c6a-49c8-8686-6bc49c117052&autoAuth=true&ctid=5af0ad61-a329-4d16-9135-7dade36700f4';

const PowerBIPortal = ({ user, onLogout }) => {
  const navigate = useNavigate();

  const handleLogout = () => {
    onLogout();
    navigate('/login');
  };

  return (
    <div style={{
      ...portalPageStyle,
      display: 'flex',
      flexDirection: 'column',
      minHeight: '100vh',
    }}>
      <header style={{
        background: PORTAL_COLORS.headerBg,
        padding: '0 24px',
        height: '64px',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'space-between',
        boxShadow: '0 2px 8px rgba(15, 39, 68, 0.12)',
        flexShrink: 0,
      }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '16px' }}>
          <Button
            type="text"
            icon={<ArrowLeftOutlined />}
            onClick={() => navigate('/')}
            style={{ color: '#FFFFFF' }}
          >
            Modules
          </Button>
          <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
            <DashboardOutlined style={{ fontSize: '20px', color: '#FFFFFF' }} />
            <span style={{ color: '#FFFFFF', fontSize: '17px', fontWeight: '600' }}>
              Power BI — Project QA Defect
            </span>
          </div>
        </div>
        <div style={{ display: 'flex', alignItems: 'center', gap: '16px' }}>
          <Text style={{ color: 'rgba(255,255,255,0.85)', fontSize: '14px' }}>
            Welcome, <strong style={{ color: '#FFFFFF' }}>{user?.username || 'User'}</strong>
          </Text>
          <Button
            icon={<LogoutOutlined />}
            onClick={handleLogout}
            style={{
              background: 'transparent',
              border: '1px solid rgba(255,255,255,0.4)',
              color: '#FFFFFF',
            }}
          >
            Logout
          </Button>
        </div>
      </header>

      <main style={{
        flex: 1,
        display: 'flex',
        flexDirection: 'column',
        padding: '16px',
        minHeight: 0,
      }}>
        <iframe
          title="Project - QA Defect"
          src={POWER_BI_EMBED_URL}
          style={{
            flex: 1,
            width: '100%',
            minHeight: 'calc(100vh - 96px)',
            border: `1px solid ${PORTAL_COLORS.border}`,
            borderRadius: '8px',
            background: PORTAL_COLORS.surface,
          }}
          frameBorder="0"
          allowFullScreen
        />
      </main>
    </div>
  );
};

export default PowerBIPortal;
