import React from 'react';
import { useNavigate } from 'react-router-dom';
import { Button, Typography } from 'antd';
import {
  FileTextOutlined,
  ReconciliationOutlined,
  LogoutOutlined,
  DashboardOutlined,
  BarChartOutlined,
  PictureOutlined,
} from '@ant-design/icons';
import { PORTAL_COLORS, portalPageStyle } from '../../../styles/portalTheme';
import '../../../styles/Dashboard.css';

const { Title, Text } = Typography;

const POWER_BI_EMBED_URL =
  process.env.REACT_APP_POWER_BI_URL ||
  'https://app.powerbi.com/reportEmbed?reportId=6cb79872-6c6a-49c8-8686-6bc49c117052&autoAuth=true&ctid=5af0ad61-a329-4d16-9135-7dade36700f4';
const POWER_BI_ENABLED = Boolean(POWER_BI_EMBED_URL);

const MainLanding = ({ user, onLogout }) => {
  const navigate = useNavigate();

  const handleLogout = () => {
    onLogout();
    navigate('/login');
  };

  const moduleCardStyle = {
    width: 300,
    height: 240,
    display: 'flex',
    flexDirection: 'column',
    alignItems: 'center',
    justifyContent: 'center',
    cursor: 'pointer',
    border: `1px solid ${PORTAL_COLORS.border}`,
    borderRadius: '10px',
    background: PORTAL_COLORS.surface,
    transition: 'all 0.2s ease',
    padding: '24px',
    boxSizing: 'border-box',
  };

  const handleCardHover = (e, entering) => {
    e.currentTarget.style.borderColor = PORTAL_COLORS.primary;
    e.currentTarget.style.boxShadow = entering ? PORTAL_COLORS.shadowHover : 'none';
    e.currentTarget.style.transform = entering ? 'translateY(-2px)' : 'translateY(0)';
  };

  const disabledModuleCardStyle = {
    ...moduleCardStyle,
    position: 'relative',
    cursor: 'not-allowed',
    opacity: 0.72,
    background: '#F8FAFC',
  };

  const handlePowerBiClick = () => {
    if (POWER_BI_ENABLED) {
      navigate('/power-bi');
    }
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
        padding: '0 32px',
        height: '64px',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'space-between',
        boxShadow: '0 2px 8px rgba(15, 39, 68, 0.12)',
      }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
          <DashboardOutlined style={{ fontSize: '22px', color: '#FFFFFF' }} />
          <span style={{ color: '#FFFFFF', fontSize: '18px', fontWeight: '600', letterSpacing: '-0.02em' }}>
            Dashboard Portal
          </span>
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
        alignItems: 'center',
        justifyContent: 'center',
        padding: '48px 24px',
      }}>
        <div style={{
          textAlign: 'center',
          marginBottom: '40px',
        }}>
          <Title level={2} style={{
            margin: '0 0 8px 0',
            color: PORTAL_COLORS.textPrimary,
            fontWeight: '600',
            letterSpacing: '-0.02em',
          }}>
            Select a Module
          </Title>
          <Text style={{ color: PORTAL_COLORS.textSecondary, fontSize: '15px' }}>
            Choose Reporting, Packing List, Power BI, or Artwork Docket to get started
          </Text>
        </div>

        <div style={{
          display: 'flex',
          gap: '24px',
          justifyContent: 'center',
          flexWrap: 'wrap',
        }}>
          <div
            role="button"
            tabIndex={0}
            onClick={() => navigate('/reporting')}
            onKeyDown={(e) => e.key === 'Enter' && navigate('/reporting')}
            style={moduleCardStyle}
            onMouseEnter={(e) => handleCardHover(e, true)}
            onMouseLeave={(e) => handleCardHover(e, false)}
          >
            <div style={{
              width: '72px',
              height: '72px',
              borderRadius: '12px',
              background: PORTAL_COLORS.primaryLight,
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              marginBottom: '20px',
            }}>
              <FileTextOutlined style={{ fontSize: '36px', color: PORTAL_COLORS.primary }} />
            </div>
            <Title level={4} style={{ margin: '0 0 6px 0', color: PORTAL_COLORS.textPrimary }}>
              Reporting
            </Title>
            <Text style={{ color: PORTAL_COLORS.textSecondary, fontSize: '13px' }}>
              Reports & analytics
            </Text>
          </div>

          <div
            role="button"
            tabIndex={0}
            onClick={() => navigate('/packing-list-dashboard')}
            onKeyDown={(e) => e.key === 'Enter' && navigate('/packing-list-dashboard')}
            style={moduleCardStyle}
            onMouseEnter={(e) => handleCardHover(e, true)}
            onMouseLeave={(e) => handleCardHover(e, false)}
          >
            <div style={{
              width: '72px',
              height: '72px',
              borderRadius: '12px',
              background: PORTAL_COLORS.primaryLight,
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              marginBottom: '20px',
            }}>
              <ReconciliationOutlined style={{ fontSize: '36px', color: PORTAL_COLORS.primary }} />
            </div>
            <Title level={4} style={{ margin: '0 0 6px 0', color: PORTAL_COLORS.textPrimary }}>
              Packing List
            </Title>
            <Text style={{ color: PORTAL_COLORS.textSecondary, fontSize: '13px' }}>
              Export & local packing
            </Text>
          </div>

          <div
            role={POWER_BI_ENABLED ? 'button' : 'presentation'}
            tabIndex={POWER_BI_ENABLED ? 0 : -1}
            aria-disabled={!POWER_BI_ENABLED}
            onClick={handlePowerBiClick}
            onKeyDown={(e) => POWER_BI_ENABLED && e.key === 'Enter' && handlePowerBiClick()}
            style={POWER_BI_ENABLED ? moduleCardStyle : disabledModuleCardStyle}
            onMouseEnter={POWER_BI_ENABLED ? (e) => handleCardHover(e, true) : undefined}
            onMouseLeave={POWER_BI_ENABLED ? (e) => handleCardHover(e, false) : undefined}
          >
            {!POWER_BI_ENABLED && (
              <span style={{
                position: 'absolute',
                top: '12px',
                right: '12px',
                background: '#FEF3C7',
                color: '#B45309',
                fontSize: '11px',
                fontWeight: '600',
                padding: '4px 10px',
                borderRadius: '999px',
                border: '1px solid #FDE68A',
                letterSpacing: '0.02em',
              }}>
                Coming Soon
              </span>
            )}
            <div style={{
              width: '72px',
              height: '72px',
              borderRadius: '12px',
              background: POWER_BI_ENABLED ? PORTAL_COLORS.primaryLight : '#E2E8F0',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              marginBottom: '20px',
            }}>
              <BarChartOutlined style={{
                fontSize: '36px',
                color: POWER_BI_ENABLED ? PORTAL_COLORS.primary : PORTAL_COLORS.textMuted,
              }} />
            </div>
            <Title level={4} style={{
              margin: '0 0 6px 0',
              color: POWER_BI_ENABLED ? PORTAL_COLORS.textPrimary : PORTAL_COLORS.textSecondary,
            }}>
              Power BI Portal
            </Title>
            <Text style={{
              color: POWER_BI_ENABLED ? PORTAL_COLORS.textSecondary : PORTAL_COLORS.textMuted,
              fontSize: '13px',
            }}>
              Business intelligence dashboards
            </Text>
          </div>

          <div
            role="presentation"
            aria-disabled
            style={disabledModuleCardStyle}
          >
            <span style={{
              position: 'absolute',
              top: '12px',
              right: '12px',
              background: '#FEF3C7',
              color: '#B45309',
              fontSize: '11px',
              fontWeight: '600',
              padding: '4px 10px',
              borderRadius: '999px',
              border: '1px solid #FDE68A',
              letterSpacing: '0.02em',
            }}>
              Coming Soon
            </span>
            <div style={{
              width: '72px',
              height: '72px',
              borderRadius: '12px',
              background: '#E2E8F0',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              marginBottom: '20px',
            }}>
              <PictureOutlined style={{
                fontSize: '36px',
                color: PORTAL_COLORS.textMuted,
              }} />
            </div>
            <Title level={4} style={{
              margin: '0 0 6px 0',
              color: PORTAL_COLORS.textSecondary,
            }}>
              Artwork Docket Module
            </Title>
            <Text style={{
              color: PORTAL_COLORS.textMuted,
              fontSize: '13px',
            }}>
              Artwork tracking & dockets
            </Text>
          </div>
        </div>
      </main>

      <footer style={{
        padding: '20px',
        textAlign: 'center',
        borderTop: `1px solid ${PORTAL_COLORS.border}`,
        background: PORTAL_COLORS.surface,
      }}>
        <Text style={{ color: PORTAL_COLORS.textMuted, fontSize: '12px' }}>
          © 2025 Dashboard Portal. All rights reserved.
        </Text>
      </footer>
    </div>
  );
};

export default MainLanding;
