import axios from 'axios';
import { API_ENDPOINTS } from '../../../../config/api';

/** Large forms (50+ WOs) — reallocate + load can take several minutes over remote DB */
export const PACKING_LONG_TIMEOUT_MS = 900000;

const packingTimeoutError = (error, action) => {
  if (error?.code === 'ECONNABORTED') {
    return new Error(
      `${action} timed out. Large forms can take 5–10 minutes — restart the backend, ` +
      'click Re-allocate once, and wait without refreshing or closing the page.'
    );
  }
  return error;
};

/** Prefer FastAPI detail over generic axios "Request failed with status code 400". */
export const getApiErrorMessage = (error, fallback = 'Request failed') => {
  const detail = error?.response?.data?.detail;
  if (typeof detail === 'string' && detail.trim()) {
    return detail;
  }
  if (Array.isArray(detail)) {
    return detail.map((d) => d.msg || JSON.stringify(d)).join('; ');
  }
  if (error?.message && !/^Request failed with status code \d+$/i.test(error.message)) {
    return error.message;
  }
  return fallback;
};

/**
 * Create a new packing list
 * @param {Object} data - Packing list data
 * @returns {Promise} API response
 */
export const createPackingList = async (data) => {
  try {
    const response = await axios.post(API_ENDPOINTS.PACKING_LIST_CREATE, data);
    return response.data;
  } catch (error) {
    console.error('Error creating packing list:', error);
    throw error;
  }
};

/**
 * Get packing lists with optional filters
 * @param {Object} filters - Filter parameters
 * @returns {Promise} API response
 */
export const getPackingLists = async (filters = {}) => {
  try {
    const response = await axios.get(API_ENDPOINTS.PACKING_LIST_GET, {
      params: filters
    });
    return response.data;
  } catch (error) {
    console.error('Error fetching packing lists:', error);
    throw error;
  }
};

/**
 * Download packing list as Excel
 * @param {Object} filters - Filter parameters
 * @returns {Promise} Blob response
 */
export const downloadPackingList = async (filters = {}) => {
  try {
    const response = await axios.get(API_ENDPOINTS.PACKING_LIST_DOWNLOAD, {
      params: filters,
      responseType: 'blob'
    });
    return response.data;
  } catch (error) {
    console.error('Error downloading packing list:', error);
    throw error;
  }
};

/**
 * Get packing list statistics
 * @returns {Promise} API response
 */
export const getPackingListStats = async () => {
  try {
    const response = await axios.get(API_ENDPOINTS.PACKING_LIST_STATS);
    return response.data;
  } catch (error) {
    console.error('Error fetching stats:', error);
    throw error;
  }
};

// Export PFL specific functions
/**
 * Create a new Export PFL packing list
 * @param {Object} data - Export PFL packing list data
 * @returns {Promise} API response
 */
export const createExportPFLPackingList = async (data) => {
  try {
    const response = await axios.post(API_ENDPOINTS.EXPORT_PFL_CREATE, data);
    return response.data;
  } catch (error) {
    console.error('Error creating Export PFL packing list:', error);
    throw error;
  }
};

/**
 * Update saved master data record
 * @param {number} masterId
 * @param {Object} data
 * @returns {Promise}
 */
export const updateMasterData = async (masterId, data) => {
  try {
    const response = await axios.put(API_ENDPOINTS.MASTER_DATA_UPDATE(masterId), data);
    return response.data;
  } catch (error) {
    console.error('Error updating master data:', error);
    throw error;
  }
};

/**
 * Get PFL Master statistics
 * @returns {Promise} API response
 */
export const getPFLMasterStats = async () => {
  try {
    const response = await axios.get(API_ENDPOINTS.EXPORT_PFL_STATS);
    return response.data;
  } catch (error) {
    console.error('Error fetching PFL Master stats:', error);
    throw error;
  }
};

/**
 * Search PFL Master data
 * @param {Object} searchParams - Search parameters
 * @returns {Promise} API response
 */
export const searchPFLMasterData = async (searchParams = {}) => {
  try {
    const response = await axios.post(API_ENDPOINTS.EXPORT_PFL_SEARCH, searchParams);
    return response.data;
  } catch (error) {
    console.error('Error searching PFL Master data:', error);
    throw error;
  }
};

/**
 * Download PFL Master file
 * @returns {Promise} Blob response
 */
export const downloadPFLMaster = async () => {
  try {
    const response = await axios.get(API_ENDPOINTS.EXPORT_PFL_DOWNLOAD, {
      responseType: 'blob'
    });
    return response.data;
  } catch (error) {
    console.error('Error downloading PFL Master:', error);
    throw error;
  }
};

/**
 * Get master data for use in other forms
 * @returns {Promise} API response
 */
export const getMasterData = async () => {
  try {
    const response = await axios.get(API_ENDPOINTS.EXPORT_PFL_MASTER_DATA);
    return response.data;
  } catch (error) {
    console.error('Error fetching master data:', error);
    throw error;
  }
};

/**
 * Get available form types
 * @returns {Promise} API response
 */
export const getFormTypes = async () => {
  try {
    const response = await axios.get(API_ENDPOINTS.EXPORT_PFL_FORM_TYPES);
    return response.data;
  } catch (error) {
    console.error('Error fetching form types:', error);
    throw error;
  }
};

/**
 * Get settings customers (for Form 01 customer dropdown)
 * @returns {Promise}
 */
export const getCustomers = async () => {
  try {
    const response = await axios.get(API_ENDPOINTS.SETTINGS_CUSTOMERS);
    return response.data;
  } catch (error) {
    console.error('Error fetching customers:', error);
    throw error;
  }
};

/**
 * Search label reference names (visitorpass.labelreferences.name)
 * @param {string} search
 * @param {number} limit
 */
export const getLabelReferences = async (search = '', limit = 100) => {
  try {
    const response = await axios.get(API_ENDPOINTS.LABEL_REFERENCES, {
      params: { search, limit },
    });
    return response.data;
  } catch (error) {
    console.error('Error fetching label references:', error);
    throw error;
  }
};

/**
 * Get work order details from visitorpass database
 * @param {string[]} workorderNumbers - Array of work order numbers
 * @returns {Promise}
 */
export const getWorkorderDetails = async (workorderNumbers) => {
  try {
    const response = await axios.post(API_ENDPOINTS.WORKORDERS_DETAILS, workorderNumbers);
    return response.data;
  } catch (error) {
    console.error('Error fetching work order details:', error);
    throw error;
  }
};

/**
 * Create Form 01 entry
 * @param {Object} payload - Form 01 data
 * @returns {Promise}
 */
export const createForm01 = async (payload) => {
  try {
    const response = await axios.post(API_ENDPOINTS.FORM01_CREATE, payload);
    return response.data;
  } catch (error) {
    console.error('Error creating Form 01:', error);
    throw error;
  }
};

/**
 * Update Form 01 entry (E Number, Date, etc.)
 * @param {number} form01Id
 * @param {Object} payload - Fields to update
 * @returns {Promise}
 */
export const updateForm01 = async (form01Id, payload) => {
  try {
    const response = await axios.post(`${API_ENDPOINTS.FORM01_BASE}/${form01Id}/update`, payload);
    return response.data;
  } catch (error) {
    console.error('Error updating Form 01:', error);
    throw error;
  }
};

/**
 * Confirm work order items for a Form 01
 * @param {number} form01Id
 * @param {Array} workorderItems
 * @returns {Promise}
 */
export const confirmWorkorders = async (form01Id, workorderItems) => {
  try {
    const response = await axios.post(
      API_ENDPOINTS.WORKORDERS_CONFIRM,
      {
        form01_id: form01Id,
        workorder_items: workorderItems,
      },
      { timeout: 120000 }
    );
    return response.data;
  } catch (error) {
    console.error('Error confirming work orders:', error);
    throw error;
  }
};

/**
 * Get Form 01 by ID
 * @param {number} form01Id
 * @returns {Promise}
 */
export const getForm01ById = async (form01Id) => {
  try {
    const response = await axios.get(`${API_ENDPOINTS.FORM01_BASE}/${form01Id}`);
    return response.data;
  } catch (error) {
    console.error('Error fetching Form 01:', error);
    throw error;
  }
};

/**
 * Get confirmed workorder items for an existing Form 01
 * @param {number} form01Id
 * @returns {Promise}
 */
export const getConfirmedWorkorders = async (form01Id) => {
  try {
    const response = await axios.get(`${API_ENDPOINTS.WORKORDERS_CONFIRMED}/${form01Id}`);
    return response.data;
  } catch (error) {
    console.error('Error fetching confirmed workorders:', error);
    throw error;
  }
};

/**
 * Delete a Form 01 entry and every related row across all tables
 * @param {number} form01Id
 * @returns {Promise}
 */
export const deleteForm01 = async (form01Id) => {
  try {
    const response = await axios.delete(`${API_ENDPOINTS.FORM01_BASE}/${form01Id}`);
    return response.data;
  } catch (error) {
    console.error('Error deleting Form 01:', error);
    throw error;
  }
};

/**
 * Get all Form 01 entries
 * @returns {Promise}
 */
export const getForm01List = async () => {
  try {
    const response = await axios.get(`${API_ENDPOINTS.FORM01_BASE}/all`);
    return response.data;
  } catch (error) {
    console.error('Error fetching Form 01 list:', error);
    throw error;
  }
};

/**
 * Get final packing list data for Form01
 * @param {number} form01Id
 * @returns {Promise}
 */
export const getFinalPackingList = async (form01Id) => {
  try {
    const response = await axios.get(`${API_ENDPOINTS.FORM01_BASE}/${form01Id}/final`);


    return response.data;
  } catch (error) {
    console.error('Error fetching final packing list:', error);
    throw error;
  }
};

/**
 * Combined final packing list load (rows + summary + carton + shipping + CTN status).
 * @param {number} form01Id
 * @returns {Promise}
 */
export const getFinalPackingListFull = async (form01Id) => {
  try {
    const response = await axios.get(
      `${API_ENDPOINTS.FORM01_BASE}/${form01Id}/final/full`,
      { timeout: PACKING_LONG_TIMEOUT_MS }
    );
    return response.data;
  } catch (error) {
    console.error('Error fetching full final packing list:', error);
    throw packingTimeoutError(error, 'Load packing list');
  }
};

/**
 * Save final packing list rows
 * @param {number} form01Id
 * @param {Array} rows
 * @returns {Promise}
 */
export const saveFinalPackingList = async (form01Id, rows) => {
  try {
    const response = await axios.post(`${API_ENDPOINTS.FORM01_BASE}/${form01Id}/final`, {
      rows,
    });
    return response.data;
  } catch (error) {
    console.error('Error saving final packing list:', error);
    throw error;
  }
};

/**
 * Preview gross/net weights per CTN from Label Weight Master (on item type select).
 */
export const previewFinalPackingWeights = async (form01Id, { workorderno, item_type, product_code, wo_color }) => {
  try {
    const response = await axios.post(
      `${API_ENDPOINTS.FORM01_BASE}/${form01Id}/final/preview-weights`,
      { workorderno, item_type, product_code, wo_color }
    );
    return response.data;
  } catch (error) {
    console.error('Error previewing weights:', error);
    throw error;
  }
};

/**
 * Download final packing list as Excel
 * @param {number} form01Id
 * @returns {Promise<Blob>}
 */
export const downloadFinalPackingList = async (form01Id) => {
  try {
    const response = await axios.get(`${API_ENDPOINTS.FORM01_BASE}/${form01Id}/final/download`, {
      responseType: 'blob',
    });
    return response.data;
  } catch (error) {
    console.error('Error downloading final packing list:', error);
    throw error;
  }
};

/**
 * Get summary calculations for final packing list
 * @param {number} form01Id
 * @returns {Promise}
 */
export const getFinalPackingListSummary = async (form01Id) => {
  try {
    const response = await axios.get(`${API_ENDPOINTS.FORM01_BASE}/${form01Id}/final/summary`);
    return response.data;
  } catch (error) {
    console.error('Error fetching final packing list summary:', error);
    throw error;
  }
};

/**
 * Get carton details (Number of Carton table) for final packing list
 * @param {number} form01Id
 * @returns {Promise}
 */
export const getFinalPackingListCartonDetails = async (form01Id) => {
  try {
    const response = await axios.get(`${API_ENDPOINTS.FORM01_BASE}/${form01Id}/final/carton-details`);
    return response.data;
  } catch (error) {
    console.error('Error fetching carton details:', error);
    throw error;
  }
};

/**
 * Get shipping details for final packing list
 * @param {number} form01Id
 * @returns {Promise}
 */
export const getFinalPackingListShippingDetails = async (form01Id) => {
  try {
    const response = await axios.get(`${API_ENDPOINTS.FORM01_BASE}/${form01Id}/final/shipping-details`);
    return response.data;
  } catch (error) {
    console.error('Error fetching shipping details:', error);
    throw error;
  }
};

/**
 * Delete saved final packing list data
 * @param {number} form01Id
 * @returns {Promise}
 */
export const deleteFinalPackingList = async (form01Id) => {
  try {
    const response = await axios.delete(`${API_ENDPOINTS.FORM01_BASE}/${form01Id}/final`);
    return response.data;
  } catch (error) {
    console.error('Error deleting final packing list:', error);
    throw error;
  }
};

/**
 * Get outer box dimensions from master data
 * @returns {Promise} API response with outer box types and dimensions
 */
export const getOuterBoxDimensions = async () => {
  try {
    // Extract base URL from FORM01_BASE and append the endpoint
    const baseUrl = API_ENDPOINTS.FORM01_BASE.replace('/form01', '');
    const response = await axios.get(`${baseUrl}/outer-box-dimensions`);
    return response.data;
  } catch (error) {
    console.error('Error fetching outer box dimensions:', error);
    throw error;
  }
};

/**
 * Allocate CTN numbers and outer box dimensions for a Form01
 * @param {number} form01Id - Form01 ID
 * @returns {Promise} API response with allocation results
 */
export const allocateCTNNumbers = async (form01Id) => {
  try {
    const response = await axios.post(
      `${API_ENDPOINTS.FORM01_BASE}/${form01Id}/allocate-ctn`,
      {},
      { timeout: PACKING_LONG_TIMEOUT_MS }
    );
    return response.data;
  } catch (error) {
    console.error('Error allocating CTN numbers:', error);
    throw packingTimeoutError(error, 'CTN allocation');
  }
};

/**
 * Re-allocate CTN numbers (clear and re-allocate)
 * @param {number} form01Id - Form01 ID
 * @returns {Promise} API response with re-allocation results
 */
export const reallocateCTNNumbers = async (form01Id) => {
  try {
    const response = await axios.post(
      `${API_ENDPOINTS.FORM01_BASE}/${form01Id}/reallocate-ctn`,
      {},
      { timeout: PACKING_LONG_TIMEOUT_MS }
    );
    return response.data;
  } catch (error) {
    console.error('Error re-allocating CTN numbers:', error);
    throw packingTimeoutError(error, 'CTN re-allocation');
  }
};

/**
 * Get CTN allocation status for a Form01
 * @param {number} form01Id - Form01 ID
 * @returns {Promise} API response with allocation status
 */
export const getCTNAllocationStatus = async (form01Id) => {
  try {
    const response = await axios.get(`${API_ENDPOINTS.FORM01_BASE}/${form01Id}/ctn-status`);
    return response.data;
  } catch (error) {
    console.error('Error fetching CTN allocation status:', error);
    throw error;
  }
};