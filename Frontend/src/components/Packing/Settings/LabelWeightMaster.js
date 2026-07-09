import React, { useState, useEffect } from 'react';
import { Table, Button, Modal, Form, Input, Select, Space, message, Popconfirm } from 'antd';
import { PlusOutlined, EditOutlined, DeleteOutlined } from '@ant-design/icons';
import axios from 'axios';
import { API_ENDPOINTS } from '../../../config/api';
import LabelReferenceSelect from '../common/LabelReferenceSelect';

const DEFAULT_LABEL_TYPES = ['Stickers', 'Heatseal', 'paper', 'CARE LABEL', 'Main Label', 'RFID', 'SWIFT ATTACH'];

const LabelWeightMaster = () => {
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(false);
  const [labelTypeOptions, setLabelTypeOptions] = useState(DEFAULT_LABEL_TYPES);
  const [modalVisible, setModalVisible] = useState(false);
  const [editingItem, setEditingItem] = useState(null);
  const [form] = Form.useForm();

  useEffect(() => {
    loadItems();
    loadLabelTypeOptions();
  }, []);

  const loadLabelTypeOptions = async () => {
    try {
      const response = await axios.get(API_ENDPOINTS.SETTINGS_LABEL_TYPE_OPTIONS);
      if (response.data?.success && Array.isArray(response.data.data)) {
        setLabelTypeOptions(response.data.data);
      }
    } catch (error) {
      console.error('Error loading label type options:', error);
      // Keep DEFAULT_LABEL_TYPES on error
    }
  };

  const loadItems = async () => {
    setLoading(true);
    try {
      const response = await axios.get(API_ENDPOINTS.SETTINGS_LABEL_WEIGHT_MASTER);
      if (response.data && response.data.success) {
        setItems(response.data.data || []);
      } else {
        message.error('Failed to load label weight master');
      }
    } catch (error) {
      console.error('Error loading label weight master:', error);
      message.error('Failed to load: ' + (error.response?.data?.detail || error.message));
    } finally {
      setLoading(false);
    }
  };

  const handleAdd = () => {
    setEditingItem(null);
    form.resetFields();
    setModalVisible(true);
  };

  const handleEdit = (record) => {
    setEditingItem(record);
    form.setFieldsValue({
      reference: record.reference,
      label_name: record.label_name,
      label_type: record.label_type,
      per_weight: record.per_weight
    });
    setModalVisible(true);
  };

  const handleDelete = async (id) => {
    try {
      const response = await axios.delete(`${API_ENDPOINTS.SETTINGS_LABEL_WEIGHT_MASTER}/${id}`);
      if (response.data && response.data.success) {
        message.success('Deleted successfully');
        loadItems();
      } else {
        message.error('Failed to delete');
      }
    } catch (error) {
      console.error('Error deleting:', error);
      message.error('Failed to delete: ' + (error.response?.data?.detail || error.message));
    }
  };

  const handleSubmit = async (values) => {
    try {
      const payload = {
        ...values,
        per_weight: parseFloat(values.per_weight)
      };
      if (editingItem) {
        const response = await axios.put(
          `${API_ENDPOINTS.SETTINGS_LABEL_WEIGHT_MASTER}/${editingItem.id}`,
          payload
        );
        if (response.data && response.data.success) {
          message.success('Updated successfully');
        } else {
          message.error('Failed to update');
        }
      } else {
        const response = await axios.post(API_ENDPOINTS.SETTINGS_LABEL_WEIGHT_MASTER, payload);
        if (response.data && response.data.success) {
          message.success('Created successfully');
        } else {
          message.error('Failed to create');
        }
      }
      setModalVisible(false);
      form.resetFields();
      loadItems();
    } catch (error) {
      console.error('Error saving:', error);
      message.error('Failed to save: ' + (error.response?.data?.detail || error.message));
    }
  };

  const columns = [
    {
      title: 'Reference',
      dataIndex: 'reference',
      key: 'reference',
    },
    {
      title: 'Label Name',
      dataIndex: 'label_name',
      key: 'label_name',
    },
    {
      title: 'Label Type',
      dataIndex: 'label_type',
      key: 'label_type',
    },
    {
      title: 'Per Weight',
      dataIndex: 'per_weight',
      key: 'per_weight',
      render: (val) => val != null ? String(val) : '-',
    },
    {
      title: 'Created At',
      dataIndex: 'created_at',
      key: 'created_at',
      render: (text) => text ? new Date(text).toLocaleString() : '-',
    },
    {
      title: 'Action',
      key: 'action',
      width: 150,
      render: (_, record) => (
        <Space>
          <Button type="link" icon={<EditOutlined />} onClick={() => handleEdit(record)}>
            Edit
          </Button>
          <Popconfirm
            title="Are you sure you want to delete this entry?"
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
      <div style={{ marginBottom: '16px', textAlign: 'right' }}>
        <Button type="primary" icon={<PlusOutlined />} onClick={handleAdd}>
          Add
        </Button>
      </div>

      <Table
        columns={columns}
        dataSource={items}
        loading={loading}
        rowKey="id"
        pagination={{ pageSize: 10 }}
      />

      <Modal
        title={editingItem ? 'Edit Label Weight' : 'Add Label Weight'}
        open={modalVisible}
        onCancel={() => {
          setModalVisible(false);
          form.resetFields();
        }}
        footer={null}
        width={500}
      >
        <Form form={form} layout="vertical" onFinish={handleSubmit}>
          <Form.Item
            label="Reference"
            name="reference"
            rules={[{ required: true, message: 'Please select reference' }]}
          >
            <LabelReferenceSelect />
          </Form.Item>

          <Form.Item
            label="Label Name"
            name="label_name"
            rules={[{ required: true, message: 'Please enter label name' }]}
          >
            <Input placeholder="Enter label name" />
          </Form.Item>

          <Form.Item
            label="Label Type"
            name="label_type"
            rules={[{ required: true, message: 'Please select label type' }]}
          >
            <Select
              placeholder="Select label type"
              showSearch
              optionFilterProp="label"
              options={labelTypeOptions.map((opt) => ({ value: opt, label: opt }))}
            />
          </Form.Item>

          <Form.Item
            label="Per Weight"
            name="per_weight"
            rules={[{ required: true, message: 'Please enter per weight' }]}
          >
            <Input type="number" step="0.01" min="0" placeholder="e.g. 0.5" />
          </Form.Item>

          <Form.Item style={{ marginBottom: 0, textAlign: 'right' }}>
            <Space>
              <Button onClick={() => { setModalVisible(false); form.resetFields(); }}>
                Cancel
              </Button>
              <Button type="primary" htmlType="submit">
                {editingItem ? 'Update' : 'Create'}
              </Button>
            </Space>
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

export default LabelWeightMaster;
