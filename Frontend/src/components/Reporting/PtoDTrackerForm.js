import React, { useState } from 'react';
import { Upload, Button, Card, message, Space } from 'antd';
import { UploadOutlined } from '@ant-design/icons';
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

const PtoDTrackerForm = () => {
  const [file, setFile] = useState(null);
  const [uploading, setUploading] = useState(false);

  const props = {
    beforeUpload: (file) => {
      setFile(file);
      return false; // Prevent automatic upload
    },
    fileList: file ? [file] : [],
  };

  const handleSubmit = async () => {
    if (!file) {
      message.warning('Please select an Excel file first');
      return;
    }

    const formData = new FormData();
    formData.append('file', file);

    setUploading(true);
    try {
      const apiBaseUrl = getApiBaseUrl();
      const response = await axios.post(`${apiBaseUrl}/ptodt-tracker/upload`, formData, {
        responseType: 'blob',
        headers: {
          'Content-Type': 'multipart/form-data',
        },
      });

      // Check if response is actually an error (JSON) instead of a blob
      if (response.data.type === 'application/json') {
        const text = await response.data.text();
        const errorData = JSON.parse(text);
        message.error(errorData.detail || 'Failed to generate report');
        return;
      }

      const url = window.URL.createObjectURL(new Blob([response.data]));
      const link = document.createElement('a');
      link.href = url;
      link.setAttribute('download', 'Production_to_Dispatch_Tracker_Report.xlsx');
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.URL.revokeObjectURL(url);
      message.success('Production to Dispatch Tracker report downloaded successfully');
      setFile(null); // Clear the file after successful download
    } catch (error) {
      console.error('Error details:', error);
      
      // Try to extract error message from response
      if (error.response && error.response.data) {
        try {
          // If it's a blob, try to read it as text
          if (error.response.data instanceof Blob) {
            const text = await error.response.data.text();
            const errorData = JSON.parse(text);
            message.error(errorData.detail || 'Failed to generate report');
          } else {
            message.error(error.response.data.detail || 'Failed to generate report');
          }
        } catch (e) {
          message.error('Failed to generate report. Please check your Excel file format.');
        }
      } else {
        message.error('Failed to generate report. Please check your network connection.');
      }
    } finally {
      setUploading(false);
    }
  };

  return (
    <div className="report-full-container">
      <Card title="Production to Dispatch Tracker Report" className="report-form-card">
        <Space direction="vertical" size="middle" style={{ width: '100%' }}>
          <div>
            <label style={{ display: 'block', marginBottom: '8px', fontWeight: 'bold' }}>
              Upload Excel File with Work Order Numbers:
            </label>
            <Upload {...props}>
              <Button icon={<UploadOutlined />} style={{ width: '100%' }}>
                Click to Upload Excel File
              </Button>
            </Upload>
            <p style={{ margin: '8px 0 0 0', fontSize: '12px', color: '#888' }}>
              📋 Excel file should have work order numbers in column A or "Works Order No" column
            </p>
          </div>
          <Button 
            type="primary" 
            block 
            onClick={handleSubmit}
            loading={uploading}
            style={{ marginTop: '16px' }}
          >
            {uploading ? 'Generating Report...' : 'Generate Report'}
          </Button>
        </Space>
        
        <div style={{ marginTop: '20px', padding: '15px', backgroundColor: '#f5f5f5', borderRadius: '6px' }}>
          <h4 style={{ margin: '0 0 10px 0', color: '#1890ff' }}>Report Description:</h4>
          <p style={{ margin: '0 0 8px 0', fontSize: '14px', color: '#666' }}>
            This report reads work order numbers from your uploaded Excel file and tracks them through different production stages including Focus Planner, Offset Planner, Digital Planner, Thermal, HT, RFID, and Dispatch departments.
          </p>
          <p style={{ margin: '0 0 8px 0', fontSize: '14px', color: '#666' }}>
            <strong>Lead Time Calculation:</strong> Calculated as business days (excluding weekends) from the <strong>earliest production stage</strong> (e.g., Focus/Offset/Digital Planner, Thermal, HT, or RFID) to either Dispatch time or current date if not yet dispatched.
          </p>
          <p style={{ margin: '0 0 8px 0', fontSize: '14px', color: '#666' }}>
            The report shows when each work order entered each stage and identifies which stage was the starting point for the lead time calculation.
          </p>
          <p style={{ margin: '0', fontSize: '14px', color: '#666', fontWeight: 'bold' }}>
            📋 Excel Format: Column A should contain work order numbers (one per row), or use a column named "Works Order No"
          </p>
        </div>
      </Card>
    </div>
  );
};

export default PtoDTrackerForm;
