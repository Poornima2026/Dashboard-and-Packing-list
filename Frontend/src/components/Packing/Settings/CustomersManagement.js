import React, { useState, useEffect } from 'react';
import { Table, Button, Modal, Form, Input, Space, message, Popconfirm, Alert } from 'antd';
import { PlusOutlined, EditOutlined, DeleteOutlined, ReloadOutlined } from '@ant-design/icons';
import axios from 'axios';
import { API_ENDPOINTS } from '../../../config/api';

const { TextArea } = Input;

const CustomersManagement = () => {
  const [customers, setCustomers] = useState([]);
  const [loading, setLoading] = useState(false);
  const [loadError, setLoadError] = useState(null);
  const [modalVisible, setModalVisible] = useState(false);
  const [editingCustomer, setEditingCustomer] = useState(null);
  const [form] = Form.useForm();

  useEffect(() => {
    loadCustomers();
  }, []);

  const loadCustomers = async () => {
    setLoading(true);
    setLoadError(null);
    try {
      // Try settings/customers first
      let response;
      try {
        response = await axios.get(API_ENDPOINTS.SETTINGS_CUSTOMERS);
      } catch (settingsErr) {
        // Fallback: try packinglist/customers (different API format)
        try {
          const plResponse = await axios.get(API_ENDPOINTS.PACKING_CUSTOMERS);
          if (plResponse.data && plResponse.data.customers) {
            setCustomers(plResponse.data.customers || []);
            return;
          }
        } catch (plErr) {
          throw settingsErr;
        }
        throw settingsErr;
      }
      if (response.data && response.data.success) {
        setCustomers(response.data.data || []);
      } else if (response.data && response.data.customers) {
        setCustomers(response.data.customers || []);
      } else {
        setLoadError('Invalid response from server');
        message.error('Failed to load customers: Invalid response');
      }
    } catch (error) {
      console.error('Error loading customers:', error);
      const errMsg = error.response?.data?.detail || error.message || 'Unknown error';
      const msg = typeof errMsg === 'string' ? errMsg : JSON.stringify(errMsg);
      setLoadError(msg + ' (Ensure backend is running on port 8010)');
      message.error('Failed to load customers');
    } finally {
      setLoading(false);
    }
  };

  const handleAdd = () => {
    setEditingCustomer(null);
    form.resetFields();
    setModalVisible(true);
  };

  const handleEdit = (customer) => {
    setEditingCustomer(customer);
    form.setFieldsValue({
      customer_name: customer.customer_name,
      account_no: customer.account_no,
      address: customer.address
    });
    setModalVisible(true);
  };

  const handleDelete = async (customerId) => {
    try {
      const response = await axios.delete(`${API_ENDPOINTS.SETTINGS_CUSTOMERS}/${customerId}`);
      if (response.data && response.data.success) {
        message.success('Customer deleted successfully');
        loadCustomers();
      } else {
        message.error('Failed to delete customer');
      }
    } catch (error) {
      console.error('Error deleting customer:', error);
      message.error('Failed to delete customer: ' + (error.response?.data?.detail || error.message));
    }
  };

  const handleSubmit = async (values) => {
    try {
      if (editingCustomer) {
        // Update existing customer
        const response = await axios.put(
          `${API_ENDPOINTS.SETTINGS_CUSTOMERS}/${editingCustomer.id}`,
          values
        );
        if (response.data && response.data.success) {
          message.success('Customer updated successfully');
        } else {
          message.error('Failed to update customer');
        }
      } else {
        // Create new customer
        const response = await axios.post(API_ENDPOINTS.SETTINGS_CUSTOMERS, values);
        if (response.data && response.data.success) {
          message.success('Customer created successfully');
        } else {
          message.error('Failed to create customer');
        }
      }
      setModalVisible(false);
      form.resetFields();
      loadCustomers();
    } catch (error) {
      console.error('Error saving customer:', error);
      if (error.response?.data?.detail) {
        message.error(error.response.data.detail);
      } else {
        message.error('Failed to save customer: ' + (error.message || 'Unknown error'));
      }
    }
  };

  const columns = [
    {
      title: 'ID',
      dataIndex: 'id',
      key: 'id',
      width: 80,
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
      title: 'Address',
      dataIndex: 'address',
      key: 'address',
      ellipsis: true,
    },
    {
      title: 'Created At',
      dataIndex: 'created_at',
      key: 'created_at',
      render: (text) => new Date(text).toLocaleString(),
    },
    {
      title: 'Action',
      key: 'action',
      width: 150,
      render: (_, record) => (
        <Space>
          <Button
            type="link"
            icon={<EditOutlined />}
            onClick={() => handleEdit(record)}
          >
            Edit
          </Button>
          <Popconfirm
            title="Are you sure you want to delete this customer?"
            onConfirm={() => handleDelete(record.id)}
            okText="Yes"
            cancelText="No"
          >
            <Button type="link" danger icon={<DeleteOutlined />}>
              Delete
            </Button>
          </Popconfirm>
        </Space>
      ),
    },
  ];

  return (
    <div>
      <div style={{ marginBottom: '16px', display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 8 }}>
        <Space>
          <Button icon={<ReloadOutlined />} onClick={loadCustomers} loading={loading}>
            Reload
          </Button>
          {loadError && (
            <Alert
              message="Failed to load"
              description={loadError}
              type="error"
              showIcon
              closable
              onClose={() => setLoadError(null)}
            />
          )}
        </Space>
        <Button type="primary" icon={<PlusOutlined />} onClick={handleAdd}>
          Add Customer
        </Button>
      </div>

      <Table
        columns={columns}
        dataSource={customers}
        loading={loading}
        rowKey="id"
        pagination={{ pageSize: 10 }}
      />

      <Modal
        title={editingCustomer ? 'Edit Customer' : 'Add Customer'}
        open={modalVisible}
        onCancel={() => {
          setModalVisible(false);
          form.resetFields();
        }}
        footer={null}
        width={600}
      >
        <Form
          form={form}
          layout="vertical"
          onFinish={handleSubmit}
        >
          <Form.Item
            label="Customer Name"
            name="customer_name"
            rules={[{ required: true, message: 'Please enter customer name' }]}
          >
            <Input placeholder="Enter customer name" />
          </Form.Item>

          <Form.Item
            label="Account No"
            name="account_no"
            rules={[{ required: false }]}
          >
            <Input placeholder="Enter account number" />
          </Form.Item>

          <Form.Item
            label="Address"
            name="address"
            rules={[{ required: false }]}
          >
            <TextArea rows={4} placeholder="Enter address" />
          </Form.Item>

          <Form.Item style={{ marginBottom: 0, textAlign: 'right' }}>
            <Space>
              <Button onClick={() => {
                setModalVisible(false);
                form.resetFields();
              }}>
                Cancel
              </Button>
              <Button type="primary" htmlType="submit">
                {editingCustomer ? 'Update' : 'Create'}
              </Button>
            </Space>
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

export default CustomersManagement;

