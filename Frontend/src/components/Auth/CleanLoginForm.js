import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import axios from 'axios';
import { API_ENDPOINTS } from '../../config/api';
import { PORTAL_COLORS, portalPageStyle } from '../../styles/portalTheme';

const CleanLoginForm = ({ onLoginSuccess, onSwitchToRegister }) => {
  const navigate = useNavigate();
  const backendBase = API_ENDPOINTS.LOGIN.replace('/auth/login', '');
  const [loading, setLoading] = useState(false);
  const [errorMessage, setErrorMessage] = useState('');
  const [formData, setFormData] = useState({
    email: '',
    password: ''
  });

  const handleInputChange = (e) => {
    const { name, value } = e.target;
    setFormData(prev => ({
      ...prev,
      [name]: value
    }));
  };

  const handleLogin = async (e) => {
    e.preventDefault();
    setLoading(true);
    setErrorMessage('');

    try {
      const response = await axios.post(API_ENDPOINTS.LOGIN, formData);

      if (response.data && response.data.access_token) {
        localStorage.setItem('token', response.data.access_token);
        localStorage.setItem('user', JSON.stringify(response.data.user));
        onLoginSuccess(response.data.user);
      } else {
        setErrorMessage('Invalid response from server. Please try again.');
      }
    } catch (error) {
      console.error('Login error:', error);
      if (error.response?.data?.detail) {
        const detail = error.response.data.detail;
        setErrorMessage(Array.isArray(detail) ? detail.map(d => d.msg).join(', ') : detail);
      } else if (error.response?.data?.message) {
        setErrorMessage(error.response.data.message);
      } else if (error.response?.status === 401) {
        setErrorMessage('Invalid email or password. Please check your credentials.');
      } else if (error.code === 'ERR_NETWORK' || !error.response) {
        setErrorMessage(`Cannot connect to backend at ${backendBase}. Verify ${backendBase}/deploy-check is reachable.`);
      } else {
        setErrorMessage('Login failed. Please verify your credentials.');
      }
    } finally {
      setLoading(false);
    }
  };

  const inputStyle = {
    width: '100%',
    padding: '12px 12px 12px 40px',
    border: `1px solid ${PORTAL_COLORS.border}`,
    borderRadius: '8px',
    fontSize: '15px',
    outline: 'none',
    transition: 'border-color 0.2s, box-shadow 0.2s',
    boxSizing: 'border-box',
    background: PORTAL_COLORS.surface,
    color: PORTAL_COLORS.textPrimary,
  };

  const handleInputFocus = (e) => {
    e.target.style.borderColor = PORTAL_COLORS.borderFocus;
    e.target.style.boxShadow = '0 0 0 3px rgba(21, 101, 192, 0.12)';
  };

  const handleInputBlur = (e) => {
    e.target.style.borderColor = PORTAL_COLORS.border;
    e.target.style.boxShadow = 'none';
  };

  return (
    <div style={{
      ...portalPageStyle,
      display: 'flex',
      flexDirection: 'column',
      alignItems: 'center',
      justifyContent: 'center',
      padding: '24px',
    }}>
      <div style={{
        width: '100%',
        maxWidth: '420px',
        background: PORTAL_COLORS.surface,
        borderRadius: '12px',
        boxShadow: PORTAL_COLORS.shadow,
        border: `1px solid ${PORTAL_COLORS.border}`,
        overflow: 'hidden',
      }}>
        <div style={{
          background: PORTAL_COLORS.headerBg,
          padding: '28px 32px 24px',
          textAlign: 'center',
        }}>
          <div style={{
            width: '52px',
            height: '52px',
            background: PORTAL_COLORS.primary,
            borderRadius: '10px',
            margin: '0 auto 16px',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
          }}>
            <svg width="26" height="26" fill="white" viewBox="0 0 24 24">
              <path d="M3 13h8V3H3v10zm0 8h8v-6H3v6zm10 0h8V11h-8v10zm0-18v6h8V3h-8z"/>
            </svg>
          </div>
          <h1 style={{
            fontSize: '24px',
            fontWeight: '600',
            color: '#FFFFFF',
            margin: '0 0 6px 0',
            letterSpacing: '-0.02em',
          }}>
            Dashboard Portal
          </h1>
          <p style={{
            color: 'rgba(255,255,255,0.75)',
            margin: 0,
            fontSize: '14px',
          }}>
            Sign in to continue
          </p>
        </div>

        <div style={{ padding: '32px' }}>
          <div style={{
            display: 'flex',
            gap: '8px',
            justifyContent: 'center',
            marginBottom: '24px',
          }}>
            <span style={{
              background: PORTAL_COLORS.primaryLight,
              color: PORTAL_COLORS.primary,
              padding: '4px 12px',
              borderRadius: '6px',
              fontSize: '12px',
              fontWeight: '600',
              border: `1px solid ${PORTAL_COLORS.primaryMuted}`,
            }}>
              Reporting
            </span>
            <span style={{
              background: PORTAL_COLORS.primaryLight,
              color: PORTAL_COLORS.primary,
              padding: '4px 12px',
              borderRadius: '6px',
              fontSize: '12px',
              fontWeight: '600',
              border: `1px solid ${PORTAL_COLORS.primaryMuted}`,
            }}>
              Packing List
            </span>
          </div>

          <form onSubmit={handleLogin}>
            <div style={{ marginBottom: '18px' }}>
              <label style={{
                display: 'block',
                fontSize: '13px',
                fontWeight: '600',
                color: PORTAL_COLORS.textPrimary,
                marginBottom: '6px',
              }}>
                Email Address
              </label>
              <div style={{ position: 'relative' }}>
                <svg style={{
                  position: 'absolute',
                  left: '12px',
                  top: '50%',
                  transform: 'translateY(-50%)',
                  width: '16px',
                  height: '16px',
                  color: PORTAL_COLORS.textMuted,
                }} fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M16 12a4 4 0 10-8 0 4 4 0 008 0zm0 0v1.5a2.5 2.5 0 005 0V12a9 9 0 10-9 9m4.5-1.206a8.959 8.959 0 01-4.5 1.207" />
                </svg>
                <input
                  type="email"
                  name="email"
                  required
                  value={formData.email}
                  onChange={handleInputChange}
                  placeholder="Enter your email address"
                  style={inputStyle}
                  onFocus={handleInputFocus}
                  onBlur={handleInputBlur}
                />
              </div>
            </div>

            <div style={{ marginBottom: '20px' }}>
              <label style={{
                display: 'block',
                fontSize: '13px',
                fontWeight: '600',
                color: PORTAL_COLORS.textPrimary,
                marginBottom: '6px',
              }}>
                Password
              </label>
              <div style={{ position: 'relative' }}>
                <svg style={{
                  position: 'absolute',
                  left: '12px',
                  top: '50%',
                  transform: 'translateY(-50%)',
                  width: '16px',
                  height: '16px',
                  color: PORTAL_COLORS.textMuted,
                }} fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 15v2m-6 4h12a2 2 0 002-2v-6a2 2 0 00-2-2H6a2 2 0 00-2 2v6a2 2 0 002 2zm10-10V7a4 4 0 00-8 0v4h8z" />
                </svg>
                <input
                  type="password"
                  name="password"
                  required
                  value={formData.password}
                  onChange={handleInputChange}
                  placeholder="Enter your password"
                  style={inputStyle}
                  onFocus={handleInputFocus}
                  onBlur={handleInputBlur}
                />
              </div>
            </div>

            {errorMessage && (
              <div style={{
                background: '#FEF2F2',
                border: '1px solid #FECACA',
                borderRadius: '8px',
                padding: '12px',
                marginBottom: '18px',
                color: '#DC2626',
                fontSize: '13px',
              }}>
                {errorMessage}
              </div>
            )}

            <button
              type="submit"
              disabled={loading}
              style={{
                width: '100%',
                padding: '12px',
                background: loading ? PORTAL_COLORS.textMuted : PORTAL_COLORS.primary,
                color: 'white',
                border: 'none',
                borderRadius: '8px',
                fontSize: '15px',
                fontWeight: '600',
                cursor: loading ? 'not-allowed' : 'pointer',
                transition: 'background 0.2s',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                gap: '8px',
              }}
              onMouseEnter={(e) => {
                if (!loading) e.target.style.background = PORTAL_COLORS.primaryHover;
              }}
              onMouseLeave={(e) => {
                if (!loading) e.target.style.background = PORTAL_COLORS.primary;
              }}
            >
              {loading ? (
                <>
                  <div style={{
                    width: '16px',
                    height: '16px',
                    border: '2px solid transparent',
                    borderTop: '2px solid white',
                    borderRadius: '50%',
                    animation: 'spin 1s linear infinite'
                  }} />
                  Signing In...
                </>
              ) : (
                'Sign In'
              )}
            </button>
          </form>

          <div style={{
            display: 'flex',
            alignItems: 'center',
            margin: '22px 0',
            gap: '12px',
          }}>
            <div style={{ flex: 1, height: '1px', background: PORTAL_COLORS.border }} />
            <span style={{ color: PORTAL_COLORS.textMuted, fontSize: '13px' }}>OR</span>
            <div style={{ flex: 1, height: '1px', background: PORTAL_COLORS.border }} />
          </div>

          <button
            type="button"
            onClick={() => {
              if (onSwitchToRegister) {
                onSwitchToRegister();
              } else {
                navigate('/register');
              }
            }}
            style={{
              width: '100%',
              padding: '12px',
              background: PORTAL_COLORS.surface,
              color: PORTAL_COLORS.primary,
              border: `1px solid ${PORTAL_COLORS.primary}`,
              borderRadius: '8px',
              fontSize: '15px',
              fontWeight: '600',
              cursor: 'pointer',
              transition: 'background 0.2s',
            }}
            onMouseEnter={(e) => {
              e.target.style.background = PORTAL_COLORS.primaryLight;
            }}
            onMouseLeave={(e) => {
              e.target.style.background = PORTAL_COLORS.surface;
            }}
          >
            Create New Account
          </button>
        </div>
      </div>

      <p style={{
        fontSize: '12px',
        color: PORTAL_COLORS.textMuted,
        marginTop: '24px',
        textAlign: 'center',
      }}>
        © 2025 Dashboard Portal — Reporting & Packing Management
      </p>

      <style>{`
        @keyframes spin {
          0% { transform: rotate(0deg); }
          100% { transform: rotate(360deg); }
        }
      `}</style>
    </div>
  );
};

export default CleanLoginForm;
