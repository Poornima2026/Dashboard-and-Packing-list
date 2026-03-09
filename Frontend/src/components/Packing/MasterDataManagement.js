import React, { useState, useEffect } from 'react';
import { Upload, Download, Trash2, Edit, Plus, FileSpreadsheet } from 'lucide-react';
import axios from 'axios';
import '../../styles/Dashboard.css';

// Get API base URL dynamically
const getApiBaseUrl = () => {
  const hostname = window.location.hostname;
  const port = '8010';
  if (hostname === 'localhost' || hostname === '127.0.0.1') {
    return `http://127.0.0.1:${port}/api`;
  }
  // Use current hostname (works from any IP address)
  return `http://${hostname}:${port}/api`;
};

const MasterDataManagement = () => {
  const [masterData, setMasterData] = useState([]);
  const [loading, setLoading] = useState(false);
  const [uploadStatus, setUploadStatus] = useState(null);
  const [selectedFile, setSelectedFile] = useState(null);
  const [departments, setDepartments] = useState([]);
  const [filterDepartment, setFilterDepartment] = useState('');
  const [filterCategory, setFilterCategory] = useState('');

  useEffect(() => {
    fetchDepartments();
    fetchMasterData();
  }, [filterDepartment, filterCategory]);

  const fetchDepartments = async () => {
    try {
      const apiBaseUrl = getApiBaseUrl();
      const response = await axios.get(`${apiBaseUrl}/packinglist/departments`);
      if (response.data.status === 'ok') {
        setDepartments(response.data.departments);
      }
    } catch (error) {
      console.error('Error fetching departments:', error);
    }
  };

  const fetchMasterData = async () => {
    setLoading(true);
    try {
      const params = {};
      if (filterDepartment) params.department_id = filterDepartment;
      if (filterCategory) params.box_category = filterCategory;

      const apiBaseUrl = getApiBaseUrl();
      const response = await axios.get(`${apiBaseUrl}/master-data`, { params });
      if (response.data.success) {
        setMasterData(response.data.data);
      }
    } catch (error) {
      console.error('Error fetching master data:', error);
    } finally {
      setLoading(false);
    }
  };

  const handleFileSelect = (event) => {
    const file = event.target.files[0];
    if (file) {
      setSelectedFile(file);
      setUploadStatus(null);
    }
  };

  const handleUpload = async () => {
    if (!selectedFile) {
      setUploadStatus({ type: 'error', message: 'Please select a file first' });
      return;
    }

    const formData = new FormData();
    formData.append('file', selectedFile);

    setLoading(true);
    setUploadStatus(null);

    try {
      const apiBaseUrl = getApiBaseUrl();
      const response = await axios.post(`${apiBaseUrl}/master-data/upload`, formData, {
        headers: { 'Content-Type': 'multipart/form-data' }
      });

      if (response.data.success) {
        setUploadStatus({
          type: 'success',
          message: `Successfully uploaded ${response.data.inserted} items`,
          details: response.data
        });
        setSelectedFile(null);
        fetchMasterData();
      }
    } catch (error) {
      setUploadStatus({
        type: 'error',
        message: error.response?.data?.detail || 'Error uploading file'
      });
    } finally {
      setLoading(false);
    }
  };

  const handleDownloadTemplate = async () => {
    try {
      const apiBaseUrl = getApiBaseUrl();
      const response = await axios.get(`${apiBaseUrl}/master-data/download-template`, {
        responseType: 'blob'
      });
      
      const url = window.URL.createObjectURL(new Blob([response.data]));
      const link = document.createElement('a');
      link.href = url;
      link.setAttribute('download', 'master_data_template.xlsx');
      document.body.appendChild(link);
      link.click();
      link.remove();
    } catch (error) {
      console.error('Error downloading template:', error);
    }
  };

  const handleExport = async () => {
    try {
      const params = {};
      if (filterDepartment) params.department_id = filterDepartment;
      if (filterCategory) params.box_category = filterCategory;

      const apiBaseUrl = getApiBaseUrl();
      const response = await axios.get(`${apiBaseUrl}/master-data/export`, {
        params,
        responseType: 'blob'
      });
      
      const url = window.URL.createObjectURL(new Blob([response.data]));
      const link = document.createElement('a');
      link.href = url;
      const timestamp = new Date().toISOString().replace(/[:.]/g, '-').slice(0, -5);
      link.setAttribute('download', `master_data_export_${timestamp}.xlsx`);
      document.body.appendChild(link);
      link.click();
      link.remove();
    } catch (error) {
      console.error('Error exporting data:', error);
    }
  };

  const handleDelete = async (id) => {
    if (!window.confirm('Are you sure you want to delete this item?')) return;

    try {
      const apiBaseUrl = getApiBaseUrl();
      await axios.delete(`${apiBaseUrl}/master-data/${id}`);
      fetchMasterData();
    } catch (error) {
      console.error('Error deleting item:', error);
      alert('Error deleting item');
    }
  };

  return (
    <div className="packing-dashboard">
      <div className="dashboard-header">
        <h1>Master Data Management</h1>
        <p>Upload and manage master data for packing operations</p>
      </div>

      {/* Upload Section */}
      <div className="card" style={{ marginBottom: '20px' }}>
        <h2 style={{ marginBottom: '20px', display: 'flex', alignItems: 'center', gap: '10px' }}>
          <Upload size={24} />
          Upload Master Data
        </h2>

        <div style={{ display: 'flex', gap: '10px', marginBottom: '15px', flexWrap: 'wrap' }}>
          <button
            onClick={handleDownloadTemplate}
            className="btn-secondary"
            style={{ display: 'flex', alignItems: 'center', gap: '8px' }}
          >
            <FileSpreadsheet size={18} />
            Download Template
          </button>

          <input
            type="file"
            accept=".xlsx,.xls"
            onChange={handleFileSelect}
            style={{ flex: 1, minWidth: '200px' }}
          />

          <button
            onClick={handleUpload}
            disabled={!selectedFile || loading}
            className="btn-primary"
            style={{ display: 'flex', alignItems: 'center', gap: '8px' }}
          >
            <Upload size={18} />
            {loading ? 'Uploading...' : 'Upload'}
          </button>
        </div>

        {uploadStatus && (
          <div
            style={{
              padding: '15px',
              borderRadius: '8px',
              backgroundColor: uploadStatus.type === 'success' ? '#d4edda' : '#f8d7da',
              color: uploadStatus.type === 'success' ? '#155724' : '#721c24',
              border: `1px solid ${uploadStatus.type === 'success' ? '#c3e6cb' : '#f5c6cb'}`
            }}
          >
            <strong>{uploadStatus.message}</strong>
            {uploadStatus.details?.errors && (
              <ul style={{ marginTop: '10px', marginLeft: '20px' }}>
                {uploadStatus.details.errors.slice(0, 5).map((error, idx) => (
                  <li key={idx}>{error}</li>
                ))}
                {uploadStatus.details.errors.length > 5 && (
                  <li>... and {uploadStatus.details.errors.length - 5} more errors</li>
                )}
              </ul>
            )}
          </div>
        )}
      </div>

      {/* Filter and Export Section */}
      <div className="card" style={{ marginBottom: '20px' }}>
        <div style={{ display: 'flex', gap: '15px', alignItems: 'center', flexWrap: 'wrap' }}>
          <div style={{ flex: 1, minWidth: '200px' }}>
            <label style={{ display: 'block', marginBottom: '5px', fontWeight: '500' }}>
              Filter by Department
            </label>
            <select
              value={filterDepartment}
              onChange={(e) => setFilterDepartment(e.target.value)}
              style={{ width: '100%', padding: '8px', borderRadius: '4px', border: '1px solid #ddd' }}
            >
              <option value="">All Departments</option>
              {departments.map((dept) => (
                <option key={dept.id} value={dept.id}>
                  {dept.name} ({dept.code})
                </option>
              ))}
            </select>
          </div>

          <div style={{ flex: 1, minWidth: '200px' }}>
            <label style={{ display: 'block', marginBottom: '5px', fontWeight: '500' }}>
              Filter by Category
            </label>
            <select
              value={filterCategory}
              onChange={(e) => setFilterCategory(e.target.value)}
              style={{ width: '100%', padding: '8px', borderRadius: '4px', border: '1px solid #ddd' }}
            >
              <option value="">All Categories</option>
              <option value="inner">Inner Box</option>
              <option value="outer">Outer Box</option>
            </select>
          </div>

          <button
            onClick={handleExport}
            className="btn-secondary"
            style={{ display: 'flex', alignItems: 'center', gap: '8px', marginTop: '20px' }}
          >
            <Download size={18} />
            Export to Excel
          </button>
        </div>
      </div>

      {/* Data Table */}
      <div className="card">
        <h2 style={{ marginBottom: '20px' }}>
          Master Data ({masterData.length} items)
        </h2>

        {loading ? (
          <div style={{ textAlign: 'center', padding: '40px' }}>Loading...</div>
        ) : masterData.length === 0 ? (
          <div style={{ textAlign: 'center', padding: '40px', color: '#666' }}>
            No master data found. Upload an Excel file to get started.
          </div>
        ) : (
          <div style={{ overflowX: 'auto' }}>
            <table style={{ width: '100%', borderCollapse: 'collapse' }}>
              <thead>
                <tr style={{ backgroundColor: '#f8f9fa', borderBottom: '2px solid #dee2e6' }}>
                  <th style={{ padding: '12px', textAlign: 'left' }}>ID</th>
                  <th style={{ padding: '12px', textAlign: 'left' }}>Department</th>
                  <th style={{ padding: '12px', textAlign: 'left' }}>Category</th>
                  <th style={{ padding: '12px', textAlign: 'left' }}>Sub Type</th>
                  <th style={{ padding: '12px', textAlign: 'left' }}>Box Type</th>
                  <th style={{ padding: '12px', textAlign: 'left' }}>Measurement</th>
                  <th style={{ padding: '12px', textAlign: 'right' }}>Weight (kg)</th>
                  <th style={{ padding: '12px', textAlign: 'right' }}>Count</th>
                  <th style={{ padding: '12px', textAlign: 'center' }}>Actions</th>
                </tr>
              </thead>
              <tbody>
                {masterData.map((item) => (
                  <tr key={item.id} style={{ borderBottom: '1px solid #dee2e6' }}>
                    <td style={{ padding: '12px' }}>{item.id}</td>
                    <td style={{ padding: '12px' }}>{item.department_name}</td>
                    <td style={{ padding: '12px' }}>
                      <span
                        style={{
                          padding: '4px 8px',
                          borderRadius: '4px',
                          backgroundColor: item.box_category === 'inner' ? '#e3f2fd' : '#fff3e0',
                          color: item.box_category === 'inner' ? '#1976d2' : '#f57c00',
                          fontSize: '12px',
                          fontWeight: '500'
                        }}
                      >
                        {item.box_category}
                      </span>
                    </td>
                    <td style={{ padding: '12px' }}>{item.sub_type}</td>
                    <td style={{ padding: '12px' }}>{item.box_type}</td>
                    <td style={{ padding: '12px' }}>{item.measurement}</td>
                    <td style={{ padding: '12px', textAlign: 'right' }}>{item.weight_kg}</td>
                    <td style={{ padding: '12px', textAlign: 'right' }}>{item.count}</td>
                    <td style={{ padding: '12px', textAlign: 'center' }}>
                      <button
                        onClick={() => handleDelete(item.id)}
                        style={{
                          padding: '6px 12px',
                          backgroundColor: '#dc3545',
                          color: 'white',
                          border: 'none',
                          borderRadius: '4px',
                          cursor: 'pointer',
                          display: 'inline-flex',
                          alignItems: 'center',
                          gap: '4px'
                        }}
                      >
                        <Trash2 size={14} />
                        Delete
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
};

export default MasterDataManagement;

