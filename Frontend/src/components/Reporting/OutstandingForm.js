import React, { useState } from 'react';
import { Upload, Button, Card, message } from 'antd';
import { UploadOutlined } from '@ant-design/icons';
import axios from 'axios';
import { API_ENDPOINTS } from '../../config/api';
import '../../styles/Dashboard.css';

const OutstandingForm = () => {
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
      const response = await axios.post(API_ENDPOINTS.OUTSTANDING_UPLOAD, formData, {
        responseType: 'blob',
        headers: {
          'Content-Type': 'multipart/form-data',
        },
      });

      const url = window.URL.createObjectURL(new Blob([response.data]));
      const link = document.createElement('a');
      link.href = url;
      link.setAttribute('download', 'Outstanding_Report.xlsx');
      document.body.appendChild(link);
      link.click();
      link.remove();
      message.success('Report downloaded successfully');
    } catch (error) {
      console.error(error);
      message.error('Failed to generate report');
    } finally {
      setUploading(false);
    }
  };

  return (
    <div className="report-full-container">
      <Card title="Outstanding Report" className="report-form-card">
        <Upload.Dragger {...props}>
          <p className="ant-upload-drag-icon">
            <UploadOutlined />
          </p>
          <p className="ant-upload-text">Click or drag Excel file to this area to upload</p>
        </Upload.Dragger>
        <Button
          type="primary"
          block
          style={{ marginTop: 16 }}
          onClick={handleSubmit}
          loading={uploading}
        >
          Upload
        </Button>
      </Card>
    </div>
  );
};

export default OutstandingForm;
