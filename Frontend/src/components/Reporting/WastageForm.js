import React, { useState } from 'react';
import { Button, DatePicker, Space, message, Card } from 'antd';
import axios from 'axios';
import dayjs from 'dayjs';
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

const WastageForm = () => {
  const [startDate, setStartDate] = useState(null);
  const [endDate, setEndDate] = useState(null);

  const handleDownload = async () => {
    if (!startDate || !endDate) {
      message.warning("Please select both start and end dates");
      return;
    }

    const start = dayjs(startDate).format('YYYY-MM-DD');
    const end = dayjs(endDate).format('YYYY-MM-DD');

    try {
      const apiBaseUrl = getApiBaseUrl();
      const response = await axios.get(`${apiBaseUrl}/reports/download`, {
        params: {
          start_date: start,
          end_date: end
        },
        responseType: 'blob'
      });

      const url = window.URL.createObjectURL(new Blob([response.data]));
      const link = document.createElement('a');
      link.href = url;
      link.setAttribute('download', 'Wastage_Report.xlsx');
      document.body.appendChild(link);
      link.click();
      link.remove();
    } catch (error) {
      console.error(error);
      message.error('Download failed');
    }
  };

  return (
    <div className="report-full-container">
      <Card title="Wastage Report" className="report-form-card">
        <Space direction="vertical" size="middle" style={{ width: '100%' }}>
          <DatePicker
            style={{ width: '100%' }}
            placeholder="Select Start Date"
            onChange={(date) => setStartDate(date)}
          />
          <DatePicker
            style={{ width: '100%' }}
            placeholder="Select End Date"
            onChange={(date) => setEndDate(date)}
          />
          <Button type="primary" block onClick={handleDownload}>
            Submit
          </Button>
        </Space>
      </Card>
    </div>
  );
};

export default WastageForm;
