import React, { useState } from 'react';
import { Upload, Button, Card, message, Alert } from 'antd';
import { UploadOutlined } from '@ant-design/icons';
import axios from 'axios';
import { API_ENDPOINTS } from '../../config/api';
import '../../styles/Dashboard.css';

const FSCForm = () => {
  const [file, setFile] = useState(null);
  const [uploading, setUploading] = useState(false);

  const props = {
    beforeUpload: (uploadFile) => {
      setFile(uploadFile);
      return false;
    },
    fileList: file ? [file] : [],
    accept: '.xlsx,.xlsm',
  };

  const handleSubmit = async () => {
    if (!file) {
      message.warning('Please select an Excel file first');
      return;
    }

    const formData = new FormData();
    formData.append('file', file);

    setUploading(true);
    message.loading('Processing file — large reports may take 30–60 seconds...', 0);

    try {
      const response = await axios.post(API_ENDPOINTS.FSC_UPLOAD, formData, {
        responseType: 'blob',
        timeout: 300000,
        headers: {
          'Content-Type': 'multipart/form-data',
        },
      });

      if (response.data.type?.includes('application/json')) {
        const text = await response.data.text();
        const payload = JSON.parse(text);
        throw new Error(payload.error || 'Failed to generate FSC report');
      }

      const url = window.URL.createObjectURL(new Blob([response.data]));
      const link = document.createElement('a');
      link.href = url;
      link.setAttribute('download', 'FSC_Report.xlsx');
      document.body.appendChild(link);
      link.click();
      link.remove();
      message.destroy();
      message.success('FSC report downloaded successfully');
    } catch (error) {
      message.destroy();
      console.error(error);
      if (error.response?.data instanceof Blob) {
        try {
          const text = await error.response.data.text();
          const payload = JSON.parse(text);
          message.error(payload.error || 'Failed to generate FSC report');
          return;
        } catch {
          // not a JSON error body
        }
      }
      message.error(error.message || 'Failed to generate FSC report');
    } finally {
      setUploading(false);
    }
  };

  return (
    <div className="report-full-container">
      <Card title="FSC Report" className="report-form-card">
        <Alert
          type="info"
          showIcon
          style={{ marginBottom: 16 }}
          message="Large sales reports (30k+ rows) may take up to a minute to process."
        />
        <Upload.Dragger {...props}>
          <p className="ant-upload-drag-icon">
            <UploadOutlined />
          </p>
          <p className="ant-upload-text">Click or drag sales report Excel file to upload</p>
          <p className="ant-upload-hint">
            Accepts standard sales exports. If column J is FSC Certificate, RM Quality / GRS / FSC
            columns are inserted automatically.
          </p>
        </Upload.Dragger>
        <Button
          type="primary"
          block
          style={{ marginTop: 16 }}
          onClick={handleSubmit}
          loading={uploading}
        >
          {uploading ? 'Processing...' : 'Generate Report'}
        </Button>
      </Card>
    </div>
  );
};

export default FSCForm;
