import React, { useState } from 'react';
import { Upload, Button, Card, message, Row, Col, Modal, DatePicker, Space } from 'antd';
import 'antd/dist/antd.css';
import { UploadOutlined, DownloadOutlined } from '@ant-design/icons';
import axios from 'axios';
import { API_ENDPOINTS } from '../../config/api';
import '../../styles/Dashboard.css';
import dayjs from 'dayjs';

const CalloutForm = () => {
  const [chart01File, setChart01File] = useState(null);
  const [chart02File, setChart02File] = useState(null);
  const [uploading01, setUploading01] = useState(false);
  const [uploading02, setUploading02] = useState(false);
  const [downloading, setDownloading] = useState(false);

  // Modal and date states
  const [isModalOpen, setIsModalOpen] = useState(false);
  const [startDate, setStartDate] = useState(null);
  const [endDate, setEndDate] = useState(null);

  const chart01Props = {
    beforeUpload: (file) => {
      setChart01File(file);
      return false;
    },
    fileList: chart01File ? [chart01File] : [],
  };

  const chart02Props = {
    beforeUpload: (file) => {
      setChart02File(file);
      return false;
    },
    fileList: chart02File ? [chart02File] : [],
  };

  const handleChartUpload = async (chartFile, endpoint, setUploading, label) => {
    if (!chartFile) {
      message.warning(`Please select a file for ${label}`);
      return;
    }

    const formData = new FormData();
    const fieldName = endpoint === 'chart01' ? 'chart01' : 'chart02';
    formData.append(fieldName, chartFile);

    setUploading(true);
    try {
      const response = await axios.post(
        endpoint === 'chart01' ? API_ENDPOINTS.CALLOUT_CHART01 : API_ENDPOINTS.CALLOUT_CHART02,
        formData
      );

      if (response.data?.rows > 0) {
        message.success(`${label} uploaded successfully (${response.data.rows} rows saved)`);
      } else if (response.data?.rows_updated >= 0) {
        message.success(`${label} updated successfully (${response.data.rows_updated} rows updated)`);
      } else if (response.data?.message) {
        message.success(response.data.message);
      } else {
        message.success(`${label} uploaded successfully`);
      }
    } catch (error) {
      console.error(`${label} upload error:`, error);
      const err = error.response?.data?.error || `Failed to upload ${label}`;
      message.error(err);
    } finally {
      setUploading(false);
    }
  };

  const handleDownloadClick = () => {
    setIsModalOpen(true); // open modal on download button click
  };

  const handleDownload = async () => {
    if (!startDate || !endDate) {
      message.warning('Please select both Start Date and End Date.');
      return;
    }

    if (dayjs(startDate).isAfter(dayjs(endDate))) {
      message.error('Start Date cannot be after End Date.');
      return;
    }

    setDownloading(true);
    setIsModalOpen(false);

    try {
      const response = await axios.get(
        API_ENDPOINTS.CALLOUT_FINAL_DOWNLOAD,
        {
          params: {
            start_date: dayjs(startDate).format('YYYY-MM-DD'),
            end_date: dayjs(endDate).format('YYYY-MM-DD'),
          },
          responseType: 'blob',
        }
      );

      const url = window.URL.createObjectURL(new Blob([response.data]));
      const link = document.createElement('a');
      link.href = url;
      link.setAttribute('download', `Callout_Final_Report_${dayjs(startDate).format('YYYYMMDD')}_${dayjs(endDate).format('YYYYMMDD')}.xlsx`);
      document.body.appendChild(link);
      link.click();
      link.remove();

      message.success('Final report downloaded successfully');
    } catch (error) {
      console.error('Download error:', error);
      message.error('Failed to download final report');
    } finally {
      setDownloading(false);
    }
  };

  return (
    <div className="report-full-container">
      <Card
        title="Callout Report Upload"
        className="report-form-card"
        extra={
          <Button
            type="primary"
            icon={<DownloadOutlined />}
            onClick={handleDownloadClick}
            loading={downloading}
            style={{ backgroundColor: 'green', borderColor: 'green', color: 'white' }}
          >
            Download Final Report
          </Button>
        }
      >
        <Row gutter={24}>
          <Col span={12}>
            <h3>Chart 01 Upload</h3>
            <Upload.Dragger {...chart01Props} style={{ padding: '20px' }}>
              <p className="ant-upload-drag-icon">
                <UploadOutlined />
              </p>
              <p className="ant-upload-text">Upload Excel for Chart 01</p>
            </Upload.Dragger>
            <Button
              type="primary"
              block
              style={{ marginTop: 12 }}
              onClick={() => handleChartUpload(chart01File, 'chart01', setUploading01, 'Chart 01')}
              loading={uploading01}
              disabled={!chart01File}
            >
              Upload Chart 01
            </Button>
          </Col>

          <Col span={12}>
            <h3>Chart 02 Upload</h3>
            <Upload.Dragger {...chart02Props} style={{ padding: '20px' }}>
              <p className="ant-upload-drag-icon">
                <UploadOutlined />
              </p>
              <p className="ant-upload-text">Upload Excel for Chart 02</p>
            </Upload.Dragger>
            <Button
              type="primary"
              block
              style={{ marginTop: 12 }}
              onClick={() => handleChartUpload(chart02File, 'chart02', setUploading02, 'Chart 02')}
              loading={uploading02}
              disabled={!chart02File}
            >
              Upload Chart 02
            </Button>
          </Col>
        </Row>

        {/* Modal for PCU Date Range Selection */}
        <Modal
          title="Select PCU Date Range"
          open={isModalOpen}
          onOk={handleDownload}
          onCancel={() => setIsModalOpen(false)}
          okText="Download"
        >
          <Space direction="vertical" size="middle" style={{ width: '100%' }}>
            <DatePicker
              placeholder="Select Start Date"
              style={{ width: '100%' }}
              onChange={(date) => setStartDate(date)}
              value={startDate}
              format="YYYY-MM-DD"
            />
            <DatePicker
              placeholder="Select End Date"
              style={{ width: '100%' }}
              onChange={(date) => setEndDate(date)}
              value={endDate}
              format="YYYY-MM-DD"
            />
          </Space>
        </Modal>
      </Card>
    </div>
  );
};

export default CalloutForm;
