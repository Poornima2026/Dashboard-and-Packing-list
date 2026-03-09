import React, { useState } from 'react';
import { Upload, Button, Card, message } from 'antd';
import { UploadOutlined } from '@ant-design/icons';
import axios from 'axios';
import { API_ENDPOINTS } from '../../config/api';
import '../../styles/Dashboard.css';

const CSLeadTimeForm = () => {
  const [file, setFile] = useState(null);
  const [uploading, setUploading] = useState(false);

  const props = {
    accept: '.xlsx',
    beforeUpload: (file) => {
      const isXlsx = file.type === 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet';
      if (!isXlsx) {
        message.error('Only .xlsx files are allowed!');
        return Upload.LIST_IGNORE;
      }
      setFile(file);
      return false; // Prevent auto upload
    },
    onRemove: () => setFile(null),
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
      const response = await axios.post(
        API_ENDPOINTS.CS_LEADTIME_UPLOAD,
        formData,
        {
          responseType: 'blob',
          headers: { 'Content-Type': 'multipart/form-data' },
        }
      );

      if (response.data.size === 0) {
        message.warning('The report was generated but contains no data.');
        return;
      }

      const blob = new Blob([response.data], {
        type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
      });
      const url = window.URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url;
      link.setAttribute('download', 'CS_LeadTime_Report.xlsx');
      document.body.appendChild(link);
      link.click();
      link.remove();

      message.success('Report downloaded successfully!');
      setFile(null); // clear after download
    } catch (error) {
      console.error(error);
      if (error.response?.data?.error) {
        message.error(error.response.data.error);
      } else {
        message.error('Failed to generate the report.');
      }
    } finally {
      setUploading(false);
    }
  };

  return (
    <div className="report-full-container">
      <Card title="CS Lead Time Report" className="report-form-card">
        <Upload.Dragger {...props}>
          <p className="ant-upload-drag-icon">
            <UploadOutlined />
          </p>
          <p className="ant-upload-text">
            Click or drag Excel (.xlsx) file to this area to upload
          </p>
          <p className="ant-upload-hint">
            Ensure your file has the 'Works Order No' column for processing.
          </p>
        </Upload.Dragger>
        <Button
          type="primary"
          block
          style={{ marginTop: 16, fontWeight: 'bold' }}
          onClick={handleSubmit}
          loading={uploading}
        >
          Upload & Download Report
        </Button>
      </Card>
    </div>
  );
};

export default CSLeadTimeForm;
