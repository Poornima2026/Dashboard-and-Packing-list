import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import axios from 'axios';
import { API_ENDPOINTS } from '../../config/api';

const CleanRegistrationForm = ({ onRegistrationSuccess, onSwitchToLogin }) => {
  const navigate = useNavigate();
  const backendBase = API_ENDPOINTS.PACKING_DEPARTMENTS.replace('/packinglist/departments', '');
  const [loading, setLoading] = useState(false);
  const [errorMessage, setErrorMessage] = useState('');
  const [successMessage, setSuccessMessage] = useState('');
  const [departments, setDepartments] = useState([]);
  const [roles, setRoles] = useState([]);
  const [selectedRoleId, setSelectedRoleId] = useState('');
  const [formData, setFormData] = useState({
    name: '',
    email: '',
    password: '',
    department_id: '',
    role_id: null
  });

  useEffect(() => {
    fetchDepartments();
    fetchRoles();
  }, []);

  const fetchDepartments = async () => {
    try {
      console.log('Fetching departments from:', API_ENDPOINTS.PACKING_DEPARTMENTS);
      const response = await axios.get(API_ENDPOINTS.PACKING_DEPARTMENTS);
      console.log('Departments response:', response.data);
      if (response.data.status === 'ok') {
        setDepartments(response.data.departments);
        console.log('Departments loaded:', response.data.departments);
      } else {
        console.error('Failed to fetch departments:', response.data);
        setErrorMessage('Failed to load departments. Please check if backend is running.');
      }
    } catch (error) {
      console.error('Error fetching departments:', error);
      console.error('Error details:', error.response?.data || error.message);
      setErrorMessage(`Cannot connect to backend server at ${backendBase}. Verify ${backendBase}/deploy-check is reachable.`);
    }
  };

  const fetchRoles = async () => {
    try {
      console.log('Fetching roles from:', API_ENDPOINTS.PACKING_ROLES);
      const response = await axios.get(API_ENDPOINTS.PACKING_ROLES);
      console.log('Roles response:', response.data);
      if (response.data.status === 'ok' && response.data.roles) {
        const parsed = Object.entries(response.data.roles).map(([code, role]) => ({
          id: role.id,
          code,
          name: role.name,
          description: role.description,
          packing_access: role.packing_access,
          reporting_access: role.reporting_access,
          admin_access: role.admin_access
        }));
        setRoles(parsed);
        console.log('Roles loaded:', parsed);
      } else {
        console.error('Failed to fetch roles:', response.data);
        setErrorMessage('Failed to load roles. Please check if backend is running.');
      }
    } catch (error) {
      console.error('Error fetching roles:', error);
      console.error('Error details:', error.response?.data || error.message);
      setErrorMessage(`Cannot connect to backend server at ${backendBase}. Verify ${backendBase}/deploy-check is reachable.`);
    }
  };

  const handleInputChange = (e) => {
    const { name, value } = e.target;
    if (name === 'role_id') {
      setSelectedRoleId(value);
      setFormData(prev => ({
        ...prev,
        role_id: value ? parseInt(value, 10) : null
      }));
      return;
    }
    setFormData(prev => ({
      ...prev,
      [name]: value
    }));
  };

  const handleRegistration = async (e) => {
    e.preventDefault();
    setLoading(true);
    setErrorMessage('');
    setSuccessMessage('');
    
    // Validation
    if (!formData.name || !formData.email || !formData.password || !formData.department_id) {
      setErrorMessage('Please fill in all required fields.');
      setLoading(false);
      return;
    }

    if (formData.password.length < 6) {
      setErrorMessage('Password must be at least 6 characters long.');
      setLoading(false);
      return;
    }

    if (!selectedRoleId) {
      setErrorMessage('Please select a role.');
      setLoading(false);
      return;
    }

    try {
      const registrationData = {
        name: formData.name,
        email: formData.email,
        password: formData.password,
        department_id: parseInt(formData.department_id, 10),
        role_id: parseInt(selectedRoleId, 10)
      };

      const response = await axios.post(API_ENDPOINTS.PACKING_REGISTER, registrationData);
      console.log('Registration response:', response.data);
      
      // Success - handle response
      setSuccessMessage('Registration successful! Redirecting to login...');

      // Wait a moment then switch to login
      setTimeout(() => {
        if (onRegistrationSuccess) {
          onRegistrationSuccess(response.data);
        }
        navigate('/login');
      }, 1500);
      
    } catch (error) {
      console.error('Registration error:', error);
      let errorMsg = '';
      if (error.response?.data?.detail) {
        errorMsg = error.response.data.detail;
      } else if (error.response?.data?.message) {
        errorMsg = error.response.data.message;
      } else if (error.response?.status === 500) {
        errorMsg = 'Server error. Please try again later.';
      } else if (error.code === 'NETWORK_ERROR') {
        errorMsg = 'Network error. Please check your connection.';
      } else {
        errorMsg = 'Registration failed. Please verify your information.';
      }
      setErrorMessage(errorMsg);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div style={{
      minHeight: '100vh',
      background: 'linear-gradient(135deg, #667eea 0%, #764ba2 100%)',
      display: 'flex',
      alignItems: 'center',
      justifyContent: 'center',
      padding: '20px',
      fontFamily: 'Inter, system-ui, sans-serif'
    }}>
      <div style={{
        width: '100%',
        maxWidth: '500px',
        background: 'white',
        borderRadius: '20px',
        boxShadow: '0 20px 40px rgba(0,0,0,0.1)',
        padding: '40px',
        border: '1px solid rgba(255,255,255,0.2)'
      }}>
        {/* Header */}
        <div style={{ textAlign: 'center', marginBottom: '30px' }}>
          <div style={{
            width: '60px',
            height: '60px',
            background: 'linear-gradient(135deg, #667eea 0%, #764ba2 100%)',
            borderRadius: '15px',
            margin: '0 auto 20px',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            boxShadow: '0 10px 20px rgba(102, 126, 234, 0.3)'
          }}>
            <svg width="24" height="24" fill="white" viewBox="0 0 24 24">
              <path d="M3 13h8V3H3v10zm0 8h8v-6H3v6zm10 0h8V11h-8v10zm0-18v6h8V3h-8z"/>
            </svg>
          </div>
          <h1 style={{
            fontSize: '28px',
            fontWeight: '700',
            color: '#1f2937',
            margin: '0 0 8px 0'
          }}>
            Create Account
          </h1>
          <p style={{
            color: '#6b7280',
            margin: '0 0 12px 0',
            fontSize: '16px'
          }}>
            Join the Dashboard Portal
          </p>
          <div style={{
            display: 'flex',
            gap: '8px',
            justifyContent: 'center',
            flexWrap: 'wrap',
            marginTop: '8px'
          }}>
            <span style={{
              background: '#e0e7ff',
              color: '#4338ca',
              padding: '4px 12px',
              borderRadius: '12px',
              fontSize: '12px',
              fontWeight: '600'
            }}>
              📊 Reporting
            </span>
            <span style={{
              background: '#dcfce7',
              color: '#166534',
              padding: '4px 12px',
              borderRadius: '12px',
              fontSize: '12px',
              fontWeight: '600'
            }}>
              📦 Packing
            </span>
          </div>
        </div>

        {/* Form */}
        <form onSubmit={handleRegistration} style={{ marginBottom: '20px' }}>
          {/* Name Field */}
          <div style={{ marginBottom: '20px' }}>
            <label style={{
              display: 'block',
              fontSize: '14px',
              fontWeight: '600',
              color: '#374151',
              marginBottom: '8px'
            }}>
              Full Name <span style={{ color: '#ef4444' }}>*</span>
            </label>
            <input
              type="text"
              name="name"
              required
              value={formData.name}
              onChange={handleInputChange}
              placeholder="Enter your full name"
              style={{
                width: '100%',
                padding: '12px 16px',
                border: '2px solid #e5e7eb',
                borderRadius: '12px',
                fontSize: '16px',
                outline: 'none',
                transition: 'all 0.2s',
                boxSizing: 'border-box'
              }}
              onFocus={(e) => {
                e.target.style.borderColor = '#667eea';
                e.target.style.boxShadow = '0 0 0 3px rgba(102, 126, 234, 0.1)';
              }}
              onBlur={(e) => {
                e.target.style.borderColor = '#e5e7eb';
                e.target.style.boxShadow = 'none';
              }}
            />
          </div>

          {/* Email Field */}
          <div style={{ marginBottom: '20px' }}>
            <label style={{
              display: 'block',
              fontSize: '14px',
              fontWeight: '600',
              color: '#374151',
              marginBottom: '8px'
            }}>
              Email Address <span style={{ color: '#ef4444' }}>*</span>
            </label>
            <input
              type="email"
              name="email"
              required
              value={formData.email}
              onChange={handleInputChange}
              placeholder="Enter your email address"
              style={{
                width: '100%',
                padding: '12px 16px',
                border: '2px solid #e5e7eb',
                borderRadius: '12px',
                fontSize: '16px',
                outline: 'none',
                transition: 'all 0.2s',
                boxSizing: 'border-box'
              }}
              onFocus={(e) => {
                e.target.style.borderColor = '#667eea';
                e.target.style.boxShadow = '0 0 0 3px rgba(102, 126, 234, 0.1)';
              }}
              onBlur={(e) => {
                e.target.style.borderColor = '#e5e7eb';
                e.target.style.boxShadow = 'none';
              }}
            />
          </div>

          {/* Password Field */}
          <div style={{ marginBottom: '20px' }}>
            <label style={{
              display: 'block',
              fontSize: '14px',
              fontWeight: '600',
              color: '#374151',
              marginBottom: '8px'
            }}>
              Password <span style={{ color: '#ef4444' }}>*</span>
            </label>
            <input
              type="password"
              name="password"
              required
              value={formData.password}
              onChange={handleInputChange}
              placeholder="Enter your password (min. 6 characters)"
              style={{
                width: '100%',
                padding: '12px 16px',
                border: '2px solid #e5e7eb',
                borderRadius: '12px',
                fontSize: '16px',
                outline: 'none',
                transition: 'all 0.2s',
                boxSizing: 'border-box'
              }}
              onFocus={(e) => {
                e.target.style.borderColor = '#667eea';
                e.target.style.boxShadow = '0 0 0 3px rgba(102, 126, 234, 0.1)';
              }}
              onBlur={(e) => {
                e.target.style.borderColor = '#e5e7eb';
                e.target.style.boxShadow = 'none';
              }}
            />
          </div>

          {/* Department Field */}
          <div style={{ marginBottom: '20px' }}>
            <label style={{
              display: 'block',
              fontSize: '14px',
              fontWeight: '600',
              color: '#374151',
              marginBottom: '8px'
            }}>
              Department <span style={{ color: '#ef4444' }}>*</span>
            </label>
            <select
              name="department_id"
              required
              value={formData.department_id}
              onChange={handleInputChange}
              style={{
                width: '100%',
                padding: '12px 16px',
                border: '2px solid #e5e7eb',
                borderRadius: '12px',
                fontSize: '16px',
                outline: 'none',
                transition: 'all 0.2s',
                boxSizing: 'border-box',
                backgroundColor: 'white'
              }}
              onFocus={(e) => {
                e.target.style.borderColor = '#667eea';
                e.target.style.boxShadow = '0 0 0 3px rgba(102, 126, 234, 0.1)';
              }}
              onBlur={(e) => {
                e.target.style.borderColor = '#e5e7eb';
                e.target.style.boxShadow = 'none';
              }}
            >
              <option value="">Select your department</option>
              {departments.map(dept => (
                <option key={dept.id} value={dept.id}>
                  {dept.name} ({dept.code})
                </option>
              ))}
            </select>
          </div>

          {/* Role Field */}
          <div style={{ marginBottom: '20px' }}>
            <label style={{
              display: 'block',
              fontSize: '14px',
              fontWeight: '600',
              color: '#374151',
              marginBottom: '8px'
            }}>
              Role <span style={{ color: '#ef4444' }}>*</span>
            </label>
            <select
              name="role_id"
              value={selectedRoleId}
              onChange={handleInputChange}
              required
              style={{
                width: '100%',
                padding: '12px 16px',
                border: '2px solid #e5e7eb',
                borderRadius: '12px',
                fontSize: '16px',
                outline: 'none',
                transition: 'all 0.2s',
                boxSizing: 'border-box',
                backgroundColor: 'white'
              }}
              onFocus={(e) => {
                e.target.style.borderColor = '#667eea';
                e.target.style.boxShadow = '0 0 0 3px rgba(102, 126, 234, 0.1)';
              }}
              onBlur={(e) => {
                e.target.style.borderColor = '#e5e7eb';
                e.target.style.boxShadow = 'none';
              }}
            >
              <option value="">Select role</option>
              {roles.map(role => (
                <option key={role.id} value={role.id}>
                  {role.name}
                </option>
              ))}
            </select>
          </div>

          {selectedRoleId && (
            <div style={{
              marginBottom: '20px',
              padding: '16px',
              borderRadius: '12px',
              border: '1px solid #e5e7eb',
              background: '#f9fafb'
            }}>
              {(() => {
                const role = roles.find(r => String(r.id) === String(selectedRoleId));
                if (!role) return null;
                return (
                  <>
                    <h4 style={{ margin: '0 0 6px', color: '#111827' }}>{role.name}</h4>
                    <p style={{ margin: '0 0 12px', color: '#6b7280', fontSize: '14px' }}>
                      {role.description}
                    </p>
                    <div style={{
                      display: 'grid',
                      gridTemplateColumns: 'repeat(3, minmax(0, 1fr))',
                      gap: '8px'
                    }}>
                      {[
                        { label: 'Packing Access', value: role.packing_access },
                        { label: 'Reporting Access', value: role.reporting_access },
                        { label: 'Admin Access', value: role.admin_access }
                      ].map(item => (
                        <div key={item.label} style={{
                          padding: '8px',
                          borderRadius: '10px',
                          border: `1px solid ${item.value ? '#a7f3d0' : '#fecdd3'}`,
                          background: item.value ? '#ecfdf5' : '#fef2f2',
                          color: item.value ? '#065f46' : '#991b1b',
                          fontSize: '13px',
                          textAlign: 'center'
                        }}>
                          {item.label}
                        </div>
                      ))}
                    </div>
                  </>
                );
              })()}
            </div>
          )}

          {/* Success Message */}
          {successMessage && (
            <div style={{
              background: '#d1fae5',
              border: '1px solid #6ee7b7',
              borderRadius: '8px',
              padding: '12px',
              marginBottom: '20px',
              color: '#065f46',
              fontSize: '14px'
            }}>
              ✓ {successMessage}
            </div>
          )}

          {/* Error Message */}
          {errorMessage && (
            <div style={{
              background: '#fef2f2',
              border: '1px solid #fecaca',
              borderRadius: '8px',
              padding: '12px',
              marginBottom: '20px',
              color: '#dc2626',
              fontSize: '14px'
            }}>
              {errorMessage}
            </div>
          )}

          {/* Submit Button */}
          <button
            type="submit"
            disabled={loading || successMessage}
            style={{
              width: '100%',
              padding: '14px',
              background: (loading || successMessage) ? '#9ca3af' : 'linear-gradient(135deg, #667eea 0%, #764ba2 100%)',
              color: 'white',
              border: 'none',
              borderRadius: '12px',
              fontSize: '16px',
              fontWeight: '600',
              cursor: (loading || successMessage) ? 'not-allowed' : 'pointer',
              transition: 'all 0.2s',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              gap: '8px'
            }}
            onMouseEnter={(e) => {
              if (!loading && !successMessage) {
                e.target.style.transform = 'translateY(-1px)';
                e.target.style.boxShadow = '0 10px 20px rgba(102, 126, 234, 0.3)';
              }
            }}
            onMouseLeave={(e) => {
              if (!loading && !successMessage) {
                e.target.style.transform = 'translateY(0)';
                e.target.style.boxShadow = 'none';
              }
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
                }}></div>
                Creating Account...
              </>
            ) : successMessage ? (
              'Account Created ✓'
            ) : (
              <>
                <svg width="16" height="16" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M18 9v3m0 0v3m0-3h3m-3 0h-3m-2-5a4 4 0 11-8 0 4 4 0 018 0zM3 20a6 6 0 0112 0v1H3v-1z" />
                </svg>
                Create Account
              </>
            )}
          </button>
        </form>

        {/* Divider */}
        <div style={{
          display: 'flex',
          alignItems: 'center',
          margin: '24px 0',
          gap: '12px'
        }}>
          <div style={{ flex: 1, height: '1px', background: '#e5e7eb' }}></div>
          <span style={{ color: '#9ca3af', fontSize: '14px' }}>OR</span>
          <div style={{ flex: 1, height: '1px', background: '#e5e7eb' }}></div>
        </div>

        {/* Switch to Login - Prominent Button */}
        <button
          onClick={() => {
            if (onSwitchToLogin) {
              onSwitchToLogin();
            } else {
              navigate('/login');
            }
          }}
          style={{
            width: '100%',
            padding: '14px',
            background: 'white',
            color: '#667eea',
            border: '2px solid #667eea',
            borderRadius: '12px',
            fontSize: '16px',
            fontWeight: '600',
            cursor: 'pointer',
            transition: 'all 0.2s',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            gap: '8px'
          }}
          onMouseEnter={(e) => {
            e.target.style.background = '#f3f4f6';
            e.target.style.transform = 'translateY(-1px)';
            e.target.style.boxShadow = '0 4px 12px rgba(102, 126, 234, 0.2)';
          }}
          onMouseLeave={(e) => {
            e.target.style.background = 'white';
            e.target.style.transform = 'translateY(0)';
            e.target.style.boxShadow = 'none';
          }}
        >
          <svg width="16" height="16" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M11 16l-4-4m0 0l4-4m-4 4h14m-5 4v1a3 3 0 01-3 3H6a3 3 0 01-3-3V7a3 3 0 013-3h7a3 3 0 013 3v1" />
          </svg>
          Back to Sign In
        </button>

        {/* Footer */}
        <div style={{ textAlign: 'center', marginTop: '24px' }}>
          <p style={{
            fontSize: '12px',
            color: '#9ca3af',
            margin: '0'
          }}>
            © 2025 Dashboard Portal - Reporting & Packing Management. All rights reserved.
          </p>
        </div>
      </div>

      <style>{`
        @keyframes spin {
          0% { transform: rotate(0deg); }
          100% { transform: rotate(360deg); }
        }
      `}</style>
    </div>
  );
};

export default CleanRegistrationForm;




