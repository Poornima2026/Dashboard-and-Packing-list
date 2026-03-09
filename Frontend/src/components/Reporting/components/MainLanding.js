import React from 'react';
import { useNavigate } from 'react-router-dom';
import { Card, Button, Space, Typography } from 'antd';
import {
  FileTextOutlined,
  ReconciliationOutlined,
  LogoutOutlined,
} from '@ant-design/icons';
import '../../../styles/Dashboard.css';

const { Title, Text } = Typography;

const MainLanding = ({ user, onLogout }) => {
  const navigate = useNavigate();

  const handleLogout = () => {
    onLogout();
    navigate('/login');
  };

  return (
    <div style={{
      minHeight: '100vh',
      background: 'linear-gradient(135deg, #667eea 0%, #764ba2 100%)',
      display: 'flex',
      flexDirection: 'column',
      alignItems: 'center',
      justifyContent: 'center',
      padding: '20px'
    }}>
      {/* Header with User Info */}
      <div style={{
        position: 'absolute',
        top: 20,
        right: 20,
        color: 'white',
        display: 'flex',
        alignItems: 'center',
        gap: '15px'
      }}>
        <Text style={{ color: 'white', fontSize: '16px' }}>
          Welcome, <strong>{user?.username || 'User'}</strong>
        </Text>
        <Button
          icon={<LogoutOutlined />}
          onClick={handleLogout}
          danger
        >
          Logout
        </Button>
      </div>

      {/* Main Content */}
      <Card
        style={{
          maxWidth: 900,
          width: '100%',
          borderRadius: '16px',
          boxShadow: '0 20px 60px rgba(0,0,0,0.3)',
        }}
      >
        <Space direction="vertical" size="large" style={{ width: '100%', textAlign: 'center' }}>
          <div>
            <Title level={1} style={{ marginBottom: 0 }}>
              🧾 Dashboard Portal
            </Title>
          </div>

          <div style={{
            display: 'flex',
            gap: '30px',
            justifyContent: 'center',
            marginTop: '40px',
            flexWrap: 'wrap'
          }}>
            {/* Reporting Dashboard Button */}
            <Card
              hoverable
              onClick={() => navigate('/reporting')}
              style={{
                width: 350,
                height: 280,
                display: 'flex',
                flexDirection: 'column',
                alignItems: 'center',
                justifyContent: 'center',
                cursor: 'pointer',
                border: '2px solid #1890ff',
                borderRadius: '12px',
                transition: 'all 0.3s ease'
              }}
              bodyStyle={{
                display: 'flex',
                flexDirection: 'column',
                alignItems: 'center',
                justifyContent: 'center',
                height: '100%',
                width: '100%'
              }}
            >
              <FileTextOutlined style={{ fontSize: '80px', color: '#1890ff', marginBottom: '20px' }} />
              <Title level={2} style={{ marginBottom: '10px' }}>
                Reporting
              </Title>
            </Card>

            {/* Packing List Dashboard Button */}
            <Card
              hoverable
              onClick={() => navigate('/packing-list-dashboard')}
              style={{
                width: 350,
                height: 280,
                display: 'flex',
                flexDirection: 'column',
                alignItems: 'center',
                justifyContent: 'center',
                cursor: 'pointer',
                border: '2px solid #52c41a',
                borderRadius: '12px',
                transition: 'all 0.3s ease'
              }}
              bodyStyle={{
                display: 'flex',
                flexDirection: 'column',
                alignItems: 'center',
                justifyContent: 'center',
                height: '100%',
                width: '100%'
              }}
            >
              <ReconciliationOutlined style={{ fontSize: '80px', color: '#52c41a', marginBottom: '20px' }} />
              <Title level={2} style={{ marginBottom: '10px' }}>
                Packing List
              </Title>
            </Card>

          </div>
        </Space>
      </Card>

      {/* Footer */}
      <Text style={{ color: 'white', marginTop: '30px', opacity: 0.8 }}>
        © 2025 Reporting Dashboard. All rights reserved.
      </Text>
    </div>
  );
};

export default MainLanding;
