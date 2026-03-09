import React, { useState } from 'react';
import { Button, DatePicker, Space, message, Card, Progress, Alert } from 'antd';
import axios from 'axios';
import dayjs from 'dayjs';
import { API_ENDPOINTS } from '../../config/api';
import '../../styles/Dashboard.css';

const CurrentWorkOrderStatusForm = () => {
  const [startDate, setStartDate] = useState(null);
  const [endDate, setEndDate] = useState(null);
  const [downloading, setDownloading] = useState(false);
  const [progress, setProgress] = useState(0);
  const [statusMessage, setStatusMessage] = useState('');

  const handleDownload = async () => {
    if (!startDate || !endDate) {
      message.warning("Please select both start and end dates");
      return;
    }

    if (dayjs(startDate).isAfter(dayjs(endDate))) {
      message.error('Start Date cannot be after End Date.');
      return;
    }

    const start = dayjs(startDate).format('YYYY-MM-DD HH:mm:ss');
    const end = dayjs(endDate).format('YYYY-MM-DD HH:mm:ss');

    setDownloading(true);
    setProgress(0);
    setStatusMessage('Preparing report...');

    try {
      // Simulate progress updates
      const progressInterval = setInterval(() => {
        setProgress(prev => {
          if (prev < 90) {
            return prev + Math.random() * 10;
          }
          return prev;
        });
      }, 200);

      setStatusMessage('Connecting to database...');
      await new Promise(resolve => setTimeout(resolve, 500));

      setStatusMessage('Querying data...');
      await new Promise(resolve => setTimeout(resolve, 500));

      setStatusMessage('Generating Excel file...');
      const response = await axios.get(API_ENDPOINTS.CURRENT_WORKORDER_DOWNLOAD, {
        params: {
          start_date: start,
          end_date: end
        },
        responseType: 'blob',
        timeout: 300000 // 5 minutes timeout
      });

      clearInterval(progressInterval);
      setProgress(100);
      setStatusMessage('Preparing download...');

      const url = window.URL.createObjectURL(new Blob([response.data]));
      const link = document.createElement('a');
      link.href = url;
      link.setAttribute('download', `Current_Work_Order_Status_${dayjs(startDate).format('YYYY-MM-DD')}_${dayjs(endDate).format('YYYY-MM-DD')}.xlsx`);
      document.body.appendChild(link);
      link.click();
      link.remove();
      
      message.success('Current Work Order Status report downloaded successfully');
      setStatusMessage('Download completed!');
    } catch (error) {
      console.error(error);
      if (error.code === 'ECONNABORTED') {
        message.error('Request timeout. The report is too large. Please try a smaller date range.');
      } else {
        message.error('Download failed. Please try again.');
      }
    } finally {
      setDownloading(false);
      setProgress(0);
      setStatusMessage('');
    }
  };

  return (
    <div className="report-full-container">
      <Card title="Current Work Order Status Report" className="report-form-card">
        <Space direction="vertical" size="middle" style={{ width: '100%' }}>
          <div>
            <label style={{ display: 'block', marginBottom: '8px', fontWeight: 'bold' }}>
              Start Date & Time:
            </label>
            <DatePicker
              style={{ width: '100%' }}
              placeholder="Select Start Date & Time"
              onChange={(date) => setStartDate(date)}
              value={startDate}
              format="YYYY-MM-DD HH:mm:ss"
              showTime={{ format: 'HH:mm:ss' }}
            />
          </div>
          <div>
            <label style={{ display: 'block', marginBottom: '8px', fontWeight: 'bold' }}>
              End Date & Time:
            </label>
            <DatePicker
              style={{ width: '100%' }}
              placeholder="Select End Date & Time"
              onChange={(date) => setEndDate(date)}
              value={endDate}
              format="YYYY-MM-DD HH:mm:ss"
              showTime={{ format: 'HH:mm:ss' }}
            />
          </div>
          {downloading && (
            <div style={{ marginBottom: '16px' }}>
              <Progress 
                percent={Math.round(progress)} 
                status={progress === 100 ? 'success' : 'active'}
                strokeColor={{
                  '0%': '#108ee9',
                  '100%': '#87d068',
                }}
              />
              {statusMessage && (
                <div style={{ textAlign: 'center', marginTop: '8px', color: '#666' }}>
                  {statusMessage}
                </div>
              )}
            </div>
          )}

          <Button 
            type="primary" 
            block 
            onClick={handleDownload}
            loading={downloading}
            style={{ marginTop: '16px' }}
          >
            {downloading ? 'Generating Report...' : 'Download Report'}
          </Button>
        </Space>
        
        <div style={{ marginTop: '20px', padding: '15px', backgroundColor: '#f5f5f5', borderRadius: '6px' }}>
          <h4 style={{ margin: '0 0 10px 0', color: '#1890ff' }}>Report Description:</h4>
          <p style={{ margin: '0 0 10px 0', fontSize: '14px', color: '#666' }}>
            This report shows the current status of work orders within the specified date and time range. 
            It displays work order numbers, creation timestamps, and the departments where they are currently located.
          </p>
          <Alert
            message="Performance Tips"
            description="For faster downloads, try using smaller date ranges (e.g., 1-7 days). Large date ranges may take longer to process."
            type="info"
            showIcon
            style={{ marginTop: '10px' }}
          />
        </div>
      </Card>
    </div>
  );
};

export default CurrentWorkOrderStatusForm;
