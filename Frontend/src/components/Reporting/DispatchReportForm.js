import React, { useEffect, useState } from 'react';
import { Button, DatePicker, Space, Card, message, Select } from 'antd';
import axios from 'axios';
import dayjs from 'dayjs';
import { API_ENDPOINTS } from '../../config/api';
import '../../styles/Dashboard.css';

const { Option } = Select;

const DispatchReportForm = () => {
  const [startDate, setStartDate] = useState(null);
  const [endDate, setEndDate] = useState(null);
  const [departments, setDepartments] = useState([]);
  const [selectedDepartment, setSelectedDepartment] = useState(null);

  useEffect(() => {
    const loadDepartments = async () => {
      try {
        const response = await axios.get(API_ENDPOINTS.DISPATCH_DEPARTMENTS);
        if (response.data && Array.isArray(response.data)) {
          setDepartments(response.data);
        } else {
          console.error('Invalid response format:', response.data);
          message.error('Failed to load departments: Invalid response format');
        }
      } catch (error) {
        console.error('Error loading departments:', error);
        if (error.response) {
          message.error(`Failed to load departments: ${error.response.data?.detail || error.response.statusText || 'Server error'}`);
        } else if (error.request) {
          message.error('Failed to load departments: No response from server');
        } else {
          message.error('Failed to load departments: ' + (error.message || 'Unknown error'));
        }
      }
    };
    loadDepartments();
  }, []);

  const handleDownload = async () => {
    if (!startDate || !endDate) {
      message.warning('Please select both start and end dates');
      return;
    }

    if (dayjs(startDate).isAfter(dayjs(endDate))) {
      message.error('Start Date cannot be after End Date.');
      return;
    }

    const start = dayjs(startDate).format('YYYY-MM-DD HH:mm:ss');
    const end = dayjs(endDate).format('YYYY-MM-DD HH:mm:ss');

    const params = {
      start_date: start,
      end_date: end,
    };
    if (selectedDepartment) {
      params.department_id = selectedDepartment;
    }

    try {
      const response = await axios.get(API_ENDPOINTS.DISPATCH_REPORT_DOWNLOAD, {
        params,
        responseType: 'blob',
        timeout: 300000,
      });

      const url = window.URL.createObjectURL(new Blob([response.data]));
      const link = document.createElement('a');
      link.href = url;
      link.setAttribute(
        'download',
        `Daily_Dispatch_Report_${dayjs(startDate).format('YYYY-MM-DD')}_${dayjs(endDate).format('YYYY-MM-DD')}.xlsx`
      );
      document.body.appendChild(link);
      link.click();
      link.remove();
      message.success('Daily Dispatch report download started');
    } catch (error) {
      console.error('Dispatch report download error:', error);
      if (error.code === 'ECONNABORTED') {
        message.error('Request timeout. Please try a smaller date range.');
      } else if (error.response) {
        // Server responded with error
        const errorMsg = error.response.data?.detail || error.response.data?.message || 'Download failed. Please try again.';
        message.error(errorMsg);
      } else if (error.request) {
        // Request made but no response
        message.error('No response from server. Please check your connection.');
      } else {
        message.error('Download failed. Please try again.');
      }
    }
  };

  return (
    <div className="report-full-container">
      <Card title="Daily Dispatch Report" className="report-form-card">
        <Space direction="vertical" size="middle" style={{ width: '100%' }}>
          <DatePicker
            style={{ width: '100%' }}
            placeholder="Select Start Date & Time"
            onChange={(date) => setStartDate(date)}
            value={startDate}
            format="YYYY-MM-DD HH:mm:ss"
            showTime={{ format: 'HH:mm:ss' }}
          />
          <DatePicker
            style={{ width: '100%' }}
            placeholder="Select End Date & Time"
            onChange={(date) => setEndDate(date)}
            value={endDate}
            format="YYYY-MM-DD HH:mm:ss"
            showTime={{ format: 'HH:mm:ss' }}
          />
          <Select
            style={{ width: '100%' }}
            placeholder="Select Department (optional)"
            onChange={setSelectedDepartment}
            value={selectedDepartment}
            allowClear
          >
            {departments.map(dep => (
              <Option key={dep.id} value={dep.id}>{dep.name}</Option>
            ))}
          </Select>
          <Button type="primary" block onClick={handleDownload}>
            Download Report
          </Button>
        </Space>
      </Card>
    </div>
  );
};

export default DispatchReportForm;
