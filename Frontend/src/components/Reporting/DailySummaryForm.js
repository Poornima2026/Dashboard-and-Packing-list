import React, { useState, useEffect } from 'react';
import { DatePicker, Select, Button, Card, message } from 'antd';
import axios from 'axios';
import dayjs from 'dayjs';
import { API_ENDPOINTS } from '../../config/api';

const { Option } = Select;

const DailySummaryForm = () => {
  const [planDate, setPlanDate] = useState(null);
  const [departments, setDepartments] = useState([]);
  const [machines, setMachines] = useState([]);
  const [selectedDepartment, setSelectedDepartment] = useState(null);
  const [selectedMachines, setSelectedMachines] = useState([]);

  // Fetch departments on mount
  useEffect(() => {
    console.log('Fetching departments from:', API_ENDPOINTS.DEPARTMENTS);
    axios.get(API_ENDPOINTS.DEPARTMENTS)
      .then(res => {
        console.log('Departments response:', res.data);
        setDepartments(res.data);
      })
      .catch(error => {
        console.error('Failed to load departments:', error);
        message.error('Failed to load departments');
      });
  }, []);

  // Fetch machines when department changes
  useEffect(() => {
    if (selectedDepartment) {
        axios.get(API_ENDPOINTS.MACHINES, {
        params: { department_id: selectedDepartment }
        })
        .then(res => setMachines(res.data))
        .catch(() => message.error('Failed to load machines'));
    } else {
        setMachines([]);
        setSelectedMachines([]);
    }
    }, [selectedDepartment]);

  const handleDownload = async () => {
    if (!planDate || !selectedDepartment || selectedMachines.length === 0) {
      message.warning("All fields are required");
      return;
    }

    try {
      const response = await axios.get(API_ENDPOINTS.DAILY_SUMMARY_DOWNLOAD, {
        params: {
          plan_date: dayjs(planDate).format('YYYY-MM-DD'),
          department_id: selectedDepartment,
          machine_ids: selectedMachines
        },
        paramsSerializer: params => {
          const query = new URLSearchParams();
          query.append("plan_date", params.plan_date);
          query.append("department_id", params.department_id);
          params.machine_ids.forEach(id => query.append("machine_ids", id));
          return query.toString();
        },
        responseType: 'blob'
      });

      const url = window.URL.createObjectURL(new Blob([response.data]));
      const link = document.createElement('a');
      link.href = url;
      link.setAttribute('download', 'Daily_Summary_Report.xlsx');
      document.body.appendChild(link);
      link.click();
      link.remove();
    } catch (error) {
      console.error(error);
      message.error('Download failed');
    }
  };

  return (
    <Card title="Daily Plan QTY Summary Report" className="report-form-card">
      <DatePicker
        style={{ width: '100%', marginBottom: 12 }}
        onChange={setPlanDate}
        placeholder="Select Plan Date"
      />
      <Select
        style={{ width: '100%', marginBottom: 12 }}
        placeholder="Select Department"
        onChange={setSelectedDepartment}
        allowClear
      >
        {departments.map(dep => (
          <Option key={dep.id} value={dep.id}>{dep.name}</Option>
        ))}
      </Select>
      <Select
        mode="multiple"
        style={{ width: '100%', marginBottom: 12 }}
        placeholder="Select Machines"
        value={selectedMachines}
        onChange={setSelectedMachines}
        disabled={!machines.length}
      >
        {machines.map(machine => (
          <Option key={machine.id} value={machine.id}>{machine.machin_number}</Option>
        ))}
      </Select>
      <Button type="primary" block onClick={handleDownload}>
        Submit
      </Button>
    </Card>
  );
};

export default DailySummaryForm;
