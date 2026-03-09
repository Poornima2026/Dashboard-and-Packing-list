import React, { useState, useEffect } from 'react';
import { Row, Col, Card, Statistic, Table, Button, Space, Typography, message, Spin } from 'antd';
import { 
  InboxOutlined, 
  TeamOutlined, 
  UserOutlined, 
  DatabaseOutlined,
  DownloadOutlined,
  ReloadOutlined
} from '@ant-design/icons';
import axios from 'axios';
import { API_ENDPOINTS } from '../../config/api';

const { Title, Text } = Typography;

const PackingDashboard = ({ user }) => {
  const [loading, setLoading] = useState(true);
  const [summary, setSummary] = useState(null);
  const [customers, setCustomers] = useState([]);
  const [departments, setDepartments] = useState([]);
  const [masterData, setMasterData] = useState([]);

  useEffect(() => {
    fetchDashboardData();
  }, []);

  const fetchDashboardData = async () => {
    setLoading(true);
    try {
      const [summaryRes, customersRes, departmentsRes, masterDataRes] = await Promise.all([
        axios.get(API_ENDPOINTS.PACKING_SUMMARY),
        axios.get(API_ENDPOINTS.PACKING_CUSTOMERS),
        axios.get(API_ENDPOINTS.PACKING_DEPARTMENTS),
        axios.get(API_ENDPOINTS.PACKING_MASTER_DATA)
      ]);

      if (summaryRes.data.status === 'ok') setSummary(summaryRes.data.summary);
      if (customersRes.data.status === 'ok') setCustomers(customersRes.data.customers);
      if (departmentsRes.data.status === 'ok') setDepartments(departmentsRes.data.departments);
      if (masterDataRes.data.status === 'ok') setMasterData(masterDataRes.data.master_data);
    } catch (error) {
      console.error('Error fetching dashboard data:', error);
      message.error('Failed to load dashboard data');
    } finally {
      setLoading(false);
    }
  };

  const handleDownloadReport = async (type) => {
    try {
      const response = await axios.get(`${API_ENDPOINTS.PACKING_SUMMARY.replace('/summary', '')}/${type}/download`, {
        responseType: 'blob'
      });
      
      const url = window.URL.createObjectURL(new Blob([response.data]));
      const link = document.createElement('a');
      link.href = url;
      link.setAttribute('download', `${type}_report.xlsx`);
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.URL.revokeObjectURL(url);
      
      message.success(`${type} report downloaded successfully`);
    } catch (error) {
      console.error(`Error downloading ${type} report:`, error);
      message.error(`Failed to download ${type} report`);
    }
  };

  const customerColumns = [
    {
      title: 'Customer ID',
      dataIndex: 'customer_id',
      key: 'customer_id',
    },
    {
      title: 'Customer Name',
      dataIndex: 'customer_name',
      key: 'customer_name',
    },
    {
      title: 'Account No',
      dataIndex: 'account_no',
      key: 'account_no',
    },
    {
      title: 'Created At',
      dataIndex: 'created_at',
      key: 'created_at',
      render: (date) => new Date(date).toLocaleDateString()
    }
  ];

  const masterDataColumns = [
    {
      title: 'Department',
      dataIndex: 'department_name',
      key: 'department_name',
    },
    {
      title: 'Box Category',
      dataIndex: 'box_category',
      key: 'box_category',
      render: (category) => (
        <Text style={{ 
          color: category === 'inner' ? '#1890ff' : '#52c41a',
          fontWeight: 'bold'
        }}>
          {category.toUpperCase()}
        </Text>
      )
    },
    {
      title: 'Sub Type',
      dataIndex: 'sub_type',
      key: 'sub_type',
    },
    {
      title: 'Box Type',
      dataIndex: 'box_type',
      key: 'box_type',
    },
    {
      title: 'Measurement (cm)',
      dataIndex: 'measurement',
      key: 'measurement',
    },
    {
      title: 'Weight (Kg)',
      dataIndex: 'weight_kg',
      key: 'weight_kg',
    },
    {
      title: 'Count',
      dataIndex: 'count',
      key: 'count',
    }
  ];

  if (loading) {
    return (
      <div style={{ textAlign: 'center', padding: '50px' }}>
        <Spin size="large" />
        <div style={{ marginTop: '16px' }}>
          <Text>Loading dashboard data...</Text>
        </div>
      </div>
    );
  }

  return (
    <div>
      <div style={{ marginBottom: '24px', display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <div>
          <Title level={2} style={{ margin: 0, color: '#1890ff' }}>
            <InboxOutlined /> Packing Module Dashboard
          </Title>
          <Text type="secondary">Manage packing operations and master data</Text>
        </div>
        <Button 
          icon={<ReloadOutlined />} 
          onClick={fetchDashboardData}
          loading={loading}
        >
          Refresh Data
        </Button>
      </div>

      {/* Summary Statistics */}
      {summary && (
        <Row gutter={[16, 16]} style={{ marginBottom: '24px' }}>
          <Col xs={24} sm={12} md={6}>
            <Card>
              <Statistic
                title="Total Customers"
                value={summary.customers}
                prefix={<TeamOutlined />}
                valueStyle={{ color: '#1890ff' }}
              />
            </Card>
          </Col>
          <Col xs={24} sm={12} md={6}>
            <Card>
              <Statistic
                title="Departments"
                value={summary.departments}
                prefix={<DatabaseOutlined />}
                valueStyle={{ color: '#52c41a' }}
              />
            </Card>
          </Col>
          <Col xs={24} sm={12} md={6}>
            <Card>
              <Statistic
                title="Master Data Records"
                value={summary.master_data_records}
                prefix={<InboxOutlined />}
                valueStyle={{ color: '#722ed1' }}
              />
            </Card>
          </Col>
          <Col xs={24} sm={12} md={6}>
            <Card>
              <Statistic
                title="Total Weight (Kg)"
                value={summary.total_weight_kg}
                precision={2}
                prefix={<InboxOutlined />}
                valueStyle={{ color: '#fa8c16' }}
              />
            </Card>
          </Col>
        </Row>
      )}

      {/* Detailed Statistics */}
      {summary && (
        <Row gutter={[16, 16]} style={{ marginBottom: '24px' }}>
          <Col xs={24} sm={8}>
            <Card>
              <Statistic
                title="Inner Box Types"
                value={summary.inner_box_types}
                valueStyle={{ color: '#1890ff' }}
              />
            </Card>
          </Col>
          <Col xs={24} sm={8}>
            <Card>
              <Statistic
                title="Outer Box Types"
                value={summary.outer_box_types}
                valueStyle={{ color: '#52c41a' }}
              />
            </Card>
          </Col>
          <Col xs={24} sm={8}>
            <Card>
              <Statistic
                title="System Users"
                value={summary.users}
                prefix={<UserOutlined />}
                valueStyle={{ color: '#722ed1' }}
              />
            </Card>
          </Col>
        </Row>
      )}

      {/* Data Tables */}
      <Row gutter={[16, 16]}>
        <Col xs={24} lg={12}>
          <Card 
            title="Customers" 
            extra={
              <Button 
                icon={<DownloadOutlined />} 
                onClick={() => handleDownloadReport('customers')}
                size="small"
              >
                Export
              </Button>
            }
          >
            <Table
              dataSource={customers}
              columns={customerColumns}
              pagination={{ pageSize: 5 }}
              size="small"
              rowKey="customer_id"
            />
          </Card>
        </Col>
        
        <Col xs={24} lg={12}>
          <Card 
            title="Master Data" 
            extra={
              <Space>
                <Button 
                  icon={<DownloadOutlined />} 
                  onClick={() => handleDownloadReport('master-data')}
                  size="small"
                >
                  Export
                </Button>
              </Space>
            }
          >
            <Table
              dataSource={masterData.slice(0, 10)} // Show first 10 records
              columns={masterDataColumns}
              pagination={{ pageSize: 5 }}
              size="small"
              rowKey="id"
              scroll={{ x: 600 }}
            />
          </Card>
        </Col>
      </Row>

      {/* Departments Info */}
      <Row gutter={[16, 16]} style={{ marginTop: '16px' }}>
        <Col xs={24}>
          <Card title="Available Departments">
            <Row gutter={[8, 8]}>
              {departments.map(dept => (
                <Col key={dept.id} xs={12} sm={8} md={6} lg={4}>
                  <Card size="small" style={{ textAlign: 'center' }}>
                    <Text strong>{dept.name}</Text>
                    <br />
                    <Text type="secondary" style={{ fontSize: '12px' }}>
                      {dept.code}
                    </Text>
                  </Card>
                </Col>
              ))}
            </Row>
          </Card>
        </Col>
      </Row>
    </div>
  );
};

export default PackingDashboard;
