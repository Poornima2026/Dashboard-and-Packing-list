// API Configuration
// Backend: 8010 | Frontend: 3000
// Localhost: leave REACT_APP_API_HOST unset (auto-detects)
// Production: set REACT_APP_API_HOST=192.168.2.18 in .env

const getApiBaseUrl = () => {
  const rawPort = process.env.REACT_APP_API_PORT || '8010';
  const port = String(rawPort).trim();

  // Production: use explicit host when set
  const apiHost = process.env.REACT_APP_API_HOST;
  if (apiHost) {
    return `http://${apiHost}:${port}/api`;
  }

  // Auto-detect: localhost vs production
  const hostname = window.location.hostname;
  if (hostname === 'localhost' || hostname === '127.0.0.1') {
    return `http://127.0.0.1:${port}/api`;
  }
  return `http://${hostname}:${port}/api`;
};

const API_BASE_URL = getApiBaseUrl();

// Alternative production URLs (uncomment as needed)
// const API_BASE_URL = 'http://192.168.3.28:8000/api';
// const API_BASE_URL = 'http://192.168.2.18:8000/api';

export const API_ENDPOINTS = {
  // Unified Authentication (uses visitorpass.users table - works for both Reporting and Packing)
  LOGIN: `${API_BASE_URL}/auth/login`,  // Unified login endpoint
  AUTH_ME: `${API_BASE_URL}/auth/me`,
  AUTH_LOGOUT: `${API_BASE_URL}/auth/logout`,
  AUTH_MODULES: `${API_BASE_URL}/auth/modules`,
  
  // Legacy endpoints (deprecated - use LOGIN instead)
  PACKING_LOGIN: `${API_BASE_URL}/auth/login`,  // Same as LOGIN
  PACKING_REGISTER: `${API_BASE_URL}/auth/register`,  // May not be available
  PACKING_ME: `${API_BASE_URL}/auth/me`,
  PACKING_LOGOUT: `${API_BASE_URL}/auth/logout`,
  PACKING_AUTH_USERS: `${API_BASE_URL}/auth/users`,
  PACKING_ROLES: `${API_BASE_URL}/auth/roles`,
  PACKING_MODULES: `${API_BASE_URL}/auth/modules`,
  
  // Packing Database
  PACKING_CUSTOMERS: `${API_BASE_URL}/packinglist/customers`,
  PACKING_DEPARTMENTS: `${API_BASE_URL}/packinglist/departments`,
  PACKING_USERS: `${API_BASE_URL}/packinglist/users`,
  PACKING_MASTER_DATA: `${API_BASE_URL}/packinglist/master-data`,
  PACKING_INNER_BOXES: `${API_BASE_URL}/packinglist/master-data/inner-boxes`,
  PACKING_OUTER_BOXES: `${API_BASE_URL}/packinglist/master-data/outer-boxes`,
  PACKING_SUMMARY: `${API_BASE_URL}/packinglist/summary`,
  
  // Reports
  REPORTS: `${API_BASE_URL}/reports`,
  REPORTS_DOWNLOAD: `${API_BASE_URL}/reports/download`,
  
  // Outstanding Reports
  OUTSTANDING_DOWNLOAD: `${API_BASE_URL}/outstanding/download`,
  OUTSTANDING_UPLOAD: `${API_BASE_URL}/outstanding/upload`,

  // FSC Report
  FSC_UPLOAD: `${API_BASE_URL}/fsc/upload`,
  
  // Order Tracking
  ORDER_TRACKING_DOWNLOAD: `${API_BASE_URL}/order-tracking/download`,
  
  // Daily Summary
  DEPARTMENTS: `${API_BASE_URL}/departments`,
  MACHINES: `${API_BASE_URL}/machines`,
  DAILY_SUMMARY_DOWNLOAD: `${API_BASE_URL}/daily-summary/download`,
  
  // Callout Reports
  CALLOUT_CHART01: `${API_BASE_URL}/callout/chart01`,
  CALLOUT_CHART02: `${API_BASE_URL}/callout/chart02`,
  CALLOUT_FINAL_DOWNLOAD: `${API_BASE_URL}/callout/final/download`,
  
  // CS Lead Time
  CS_LEADTIME_UPLOAD: `${API_BASE_URL}/csleadtime/upload`,
  
  // PtoDT Tracker
  PTODT_DOWNLOAD: `${API_BASE_URL}/ptodt-tracker/download`,
  
  // Current Work Order Status
  CURRENT_WORKORDER_DOWNLOAD: `${API_BASE_URL}/current-workorder-status/download`,

  // Daily Dispatch Report
  DISPATCH_REPORT_DOWNLOAD: `${API_BASE_URL}/dispatch-report/download`,
  DISPATCH_DEPARTMENTS: `${API_BASE_URL}/dispatch-report/departments`,
  
  // Packing List
  PACKING_LIST_CREATE: `${API_BASE_URL}/packing-list/create`,
  PACKING_LIST_GET: `${API_BASE_URL}/packing-list`,
  PACKING_LIST_DOWNLOAD: `${API_BASE_URL}/packing-list/download`,
  PACKING_LIST_STATS: `${API_BASE_URL}/packing-list/stats`,
  
  // Export PFL
  EXPORT_PFL_CREATE: `${API_BASE_URL}/export-pfl/create`,
  EXPORT_PFL_STATS: `${API_BASE_URL}/export-pfl/stats`,
  EXPORT_PFL_SEARCH: `${API_BASE_URL}/export-pfl/search`,
  EXPORT_PFL_DOWNLOAD: `${API_BASE_URL}/export-pfl/download`,
  EXPORT_PFL_MASTER_DATA: `${API_BASE_URL}/export-pfl/master-data`,
  MASTER_DATA_VIEW: `${API_BASE_URL}/master-data/view`,
  LABEL_REFERENCES: `${API_BASE_URL}/label-references`,
  MASTER_DATA_UPDATE: (masterId) => `${API_BASE_URL}/master-data/${masterId}`,
  EXPORT_PFL_FORM_TYPES: `${API_BASE_URL}/export-pfl/form-types`,
  WORKORDERS_CONFIRMED: `${API_BASE_URL}/workorders/confirmed`,
  WORKORDERS_DETAILS: `${API_BASE_URL}/workorders/details`,
  WORKORDERS_CONFIRM: `${API_BASE_URL}/workorders/confirm`,
  SETTINGS_CUSTOMERS: `${API_BASE_URL}/settings/customers`,
  SETTINGS_LABEL_WEIGHT_MASTER: `${API_BASE_URL}/settings/label-weight-master`,
  SETTINGS_LABEL_TYPE_OPTIONS: `${API_BASE_URL}/settings/label-type-options`,
  FORM01_CREATE: `${API_BASE_URL}/form01/create`,
  // Form01 Final Packing List
  FORM01_BASE: `${API_BASE_URL}/form01`,
  FORM01_ALLOCATE_CTN: (form01Id) => `${API_BASE_URL}/form01/${form01Id}/allocate-ctn`
};

export default API_ENDPOINTS;
