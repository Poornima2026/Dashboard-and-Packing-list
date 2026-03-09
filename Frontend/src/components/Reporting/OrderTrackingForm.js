import React, { useState } from 'react';
import { Button, DatePicker, Space, Card, message } from 'antd';
import axios from 'axios';
import dayjs from 'dayjs';
import { API_ENDPOINTS } from '../../config/api';
import '../../styles/Dashboard.css';

const OrderTrackingForm = () => {
  const [startDate, setStartDate] = useState(null);
  const [endDate, setEndDate] = useState(null);

  const handleDownload = async () => {
    if (!startDate || !endDate) {
      message.warning('Please select both start and end dates');
      return;
    }

    const start = dayjs(startDate).format('YYYY-MM-DD');
    const end = dayjs(endDate).format('YYYY-MM-DD');

    try {
      const response = await axios.get(
        API_ENDPOINTS.ORDER_TRACKING_DOWNLOAD,
        {
          params: {
            start_date: start,
            end_date: end,
          },
          responseType: 'blob',
        }
      );

      const url = window.URL.createObjectURL(new Blob([response.data]));
      const link = document.createElement('a');
      link.href = url;
      link.setAttribute('download', 'Order_Tracking_Report.xlsx');
      document.body.appendChild(link);
      link.click();
      document.body.removeChild(link);
      message.success('Download started');
    } catch (error) {
      console.error(error);
      message.error('Download failed');
    }
  };

  return (
    <div className="report-full-container">
      <Card title="Order Tracking Report" className="report-form-card">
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

export default OrderTrackingForm;
