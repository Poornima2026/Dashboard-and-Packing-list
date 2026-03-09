import React, { useState, useEffect } from 'react';
import { Card, Form, Input, Button, Space, message, Select, InputNumber, Row, Col, Table, Popconfirm, Tag, Divider } from 'antd';
import { ArrowLeftOutlined, PlusOutlined, DeleteOutlined, ReloadOutlined, EyeOutlined } from '@ant-design/icons';
import { createExportPFLPackingList } from '../services/api';
import axios from 'axios';

const { Option } = Select;

const ExportPFLDetailedForm = ({ selectedType, selectedDepartment, selectedFormType, onBack, onReset, onSuccess }) => {
  const [form] = Form.useForm();
  const [loading, setLoading] = useState(false);
  const [formSubmitted, setFormSubmitted] = useState(false);
  const [innerBoxItems, setInnerBoxItems] = useState([]);
  const [outerBoxItems, setOuterBoxItems] = useState([]);
  const [customers, setCustomers] = useState([]);
  const [masterDataList, setMasterDataList] = useState([]);
  const [masterDataLoading, setMasterDataLoading] = useState(false);
  const [expandedRowKeys, setExpandedRowKeys] = useState([]);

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

  // Fetch customers from API
  useEffect(() => {
    const fetchCustomers = async () => {
      try {
        const apiBaseUrl = getApiBaseUrl();
        const response = await axios.get(`${apiBaseUrl}/settings/customers`);
        if (response.data && response.data.success) {
          // API returns { success: true, data: [...], count: ... }
          setCustomers(response.data.data || []);
        } else {
          message.error('Failed to load customers');
        }
      } catch (error) {
        console.error('Error fetching customers:', error);
        message.error('Error loading customers: ' + (error.response?.data?.detail || error.message));
      }
    };
    fetchCustomers();
    fetchMasterData(); // Load master data on mount
  }, []);

  // Fetch master data from database
  const fetchMasterData = async () => {
    setMasterDataLoading(true);
    try {
      const apiBaseUrl = getApiBaseUrl();
      const response = await axios.get(`${apiBaseUrl}/master-data/view`);
      if (response.data && response.data.success) {
        setMasterDataList(response.data.data || []);
      } else {
        message.error('Failed to load master data');
      }
    } catch (error) {
      console.error('Error fetching master data:', error);
      message.error('Error loading master data: ' + (error.response?.data?.detail || error.message));
    } finally {
      setMasterDataLoading(false);
    }
  };

  // Delete master data
  const handleDeleteMasterData = async (masterId) => {
    try {
      const apiBaseUrl = getApiBaseUrl();
      const response = await axios.delete(`${apiBaseUrl}/master-data/${masterId}`);
      if (response.data && response.data.success) {
        message.success('Master data deleted successfully');
        fetchMasterData(); // Refresh the list
      } else {
        message.error('Failed to delete master data');
      }
    } catch (error) {
      console.error('Error deleting master data:', error);
      message.error('Error deleting master data: ' + (error.response?.data?.detail || error.message));
    }
  };

  // Debug: Log outerBoxItems whenever it changes
  useEffect(() => {
    console.log('📦 outerBoxItems state updated:', outerBoxItems);
  }, [outerBoxItems]);

  // Inner Box Type options
  const innerBoxTypes = [
    'Kandy',
    'Small',
    'Bodyline',
    'Large'
  ];



  // Outer Box Type options
  const outerBoxTypes = [
    'Large',
    'Medium',
    'Small'
  ];

  // Outer Box Dimensions
  const outerBoxDimensions = {
    'Small': '15(H) * 20(W) * 23(L)',
    'Medium': '20(H) * 25(W) * 30(L)',
    'Large': '25(H) * 30(W) * 40(L)'
  };

  // Sub Box options (same for all outer box types)
  const subBoxTypes = [
    'Kandy',
    'Small',
    'Bodyline',
    'Large'
  ];

  // Add inner box item
  const addInnerBoxItem = () => {
    const newItem = {
      key: Date.now(),
      boxType: '',
      qty: 0
    };
    setInnerBoxItems([...innerBoxItems, newItem]);
  };

  // Add outer box item
  const addOuterBoxItem = () => {
    const newItem = {
      key: Date.now(),
      boxType: '',
      dimension: '',
      subBox: '',
      weight: 0,
      qty: 0
    };
    setOuterBoxItems([...outerBoxItems, newItem]);
  };

  // Update inner box item
  const updateInnerBoxItem = (key, field, value) => {
    setInnerBoxItems(innerBoxItems.map(item => {
      if (item.key === key) {
        return { ...item, [field]: value };
      }
      return item;
    }));
  };

  // Update outer box item
  const updateOuterBoxItem = (key, field, value) => {
    setOuterBoxItems(prevItems => {
      return prevItems.map(item => {
        if (item.key === key) {
          const updatedItem = { ...item, [field]: value };
          // Auto-populate dimension when box type is selected
          if (field === 'boxType') {
            if (value && outerBoxDimensions[value]) {
              updatedItem.dimension = outerBoxDimensions[value];
              console.log(`✅ Auto-filled dimension for ${value}:`, outerBoxDimensions[value]);
            } else {
              // Clear dimension if box type is cleared
              updatedItem.dimension = '';
            }
          }
          // Ensure dimension is always synced with boxType
          if (updatedItem.boxType && !updatedItem.dimension && outerBoxDimensions[updatedItem.boxType]) {
            updatedItem.dimension = outerBoxDimensions[updatedItem.boxType];
          }
          console.log('Updated outer box item:', updatedItem);
          return updatedItem;
        }
        return item;
      });
    });
  };

  // Remove inner box item
  const removeInnerBoxItem = (key) => {
    setInnerBoxItems(innerBoxItems.filter(item => item.key !== key));
  };

  // Remove outer box item
  const removeOuterBoxItem = (key) => {
    setOuterBoxItems(outerBoxItems.filter(item => item.key !== key));
  };

  const handleSubmit = async (values) => {
    // Validation
    if (innerBoxItems.length === 0 && outerBoxItems.length === 0) {
      message.error('Please add at least one inner box or outer box item');
      return;
    }

    setLoading(true);
    try {
      const items = [];

      // Process Inner Box Items
      innerBoxItems.forEach((item) => {
        if (item.boxType && item.qty > 0) {
          items.push({
            item_name: `Inner Box - ${item.boxType}`,
            quantity: item.qty,
            unit: 'Boxes',
            weight: 0,
            inner_box_size: item.boxType,
            inner_box_dimension: '',
            qty_per_inner_box: item.qty,
            max_qty_per_inner_box: item.qty,
            outer_box_type: '',
            outer_box_sub_type: '',
            outer_box_dimension: '',
            qty_per_outer_box: 0,
            max_qty_per_outer_box: 0
          });
        }
      });

      // Process Outer Box Items
      outerBoxItems.forEach((item) => {
        if (item.boxType && item.qty > 0) {
          // Get dimension from state or lookup
          const dimension = item.dimension || outerBoxDimensions[item.boxType] || '';

          items.push({
            item_name: `Outer Box - ${item.boxType}${item.subBox ? ` (${item.subBox})` : ''}`,
            quantity: item.qty,
            unit: 'Boxes',
            weight: parseFloat(item.weight) || 0,
            inner_box_size: '',
            inner_box_dimension: '',
            qty_per_inner_box: 0,
            max_qty_per_inner_box: 0,
            outer_box_type: item.boxType,
            outer_box_sub_type: item.subBox || '',
            outer_box_dimension: dimension,
            qty_per_outer_box: item.qty,
            max_qty_per_outer_box: item.qty
          });
        }
      });

      // Create payload
      const exportPayload = {
        form_type: 'Master Data',
        customer_id: values.customer_id || null,
        customer_name: values.customer_name || '',
        reference_no: values.reference_no || '',
        department: selectedDepartment,
        remarks: values.remarks || null,
        created_by: 'system',
        items: items
      };

      console.log('=== SUBMITTING PAYLOAD ===');
      console.log('Items:', JSON.stringify(items, null, 2));

      // Submit to API
      const response = await createExportPFLPackingList(exportPayload);

      if (response.success) {
        message.success('Master Data packing list saved to database successfully!');
        setFormSubmitted(true);
        form.resetFields();
        setInnerBoxItems([]);
        setOuterBoxItems([]);
        fetchMasterData(); // Refresh the master data list
      } else {
        message.error('Failed to save Master Data packing list');
      }
    } catch (error) {
      console.error('Error submitting form:', error);
      message.error('Failed to create packing list: ' + (error.message || 'Unknown error'));
    } finally {
      setLoading(false);
    }
  };

  const handleReset = () => {
    setFormSubmitted(false);
    form.resetFields();
    setInnerBoxItems([]);
    setOuterBoxItems([]);
  };

  // Inner Box table columns
  const innerBoxColumns = [
    {
      title: 'Box Type',
      dataIndex: 'boxType',
      key: 'boxType',
      render: (text, record) => (
        <Select
          value={text}
          onChange={(value) => updateInnerBoxItem(record.key, 'boxType', value)}
          placeholder="Select box type"
          style={{ width: '100%' }}
        >
          {innerBoxTypes.map(type => (
            <Option key={type} value={type}>{type}</Option>
          ))}
        </Select>
      ),
    },
    {
      title: 'Qty',
      dataIndex: 'qty',
      key: 'qty',
      render: (text, record) => (
        <InputNumber
          value={text}
          onChange={(value) => updateInnerBoxItem(record.key, 'qty', value || 0)}
          min={0}
          style={{ width: '100%' }}
        />
      ),
    },
    {
      title: 'Action',
      key: 'action',
      render: (_, record) => (
        <Button
          danger
          icon={<DeleteOutlined />}
          onClick={() => removeInnerBoxItem(record.key)}
        />
      ),
    },
  ];

  // Outer Box table columns
  const outerBoxColumns = [
    {
      title: 'Box Type',
      dataIndex: 'boxType',
      key: 'boxType',
      render: (text, record) => (
        <Select
          value={text}
          onChange={(value) => updateOuterBoxItem(record.key, 'boxType', value)}
          placeholder="Select box type"
          style={{ width: '100%' }}
        >
          {outerBoxTypes.map(type => (
            <Option key={type} value={type}>{type}</Option>
          ))}
        </Select>
      ),
    },
    {
      title: 'Dimension',
      dataIndex: 'dimension',
      key: 'dimension',
      render: (text, record) => {
        // Get dimension from record first, then fallback to lookup from boxType
        // This ensures dimension is always displayed correctly when boxType changes
        const displayDimension = record.dimension || 
          (record.boxType && outerBoxDimensions[record.boxType] ? outerBoxDimensions[record.boxType] : '') || 
          '';
        return (
          <Input
            value={displayDimension}
            readOnly
            placeholder="Auto-filled when box type is selected"
            style={{ width: '100%', backgroundColor: '#f5f5f5' }}
          />
        );
      },
    },
    {
      title: 'Sub Box',
      dataIndex: 'subBox',
      key: 'subBox',
      render: (text, record) => (
        <Select
          value={text}
          onChange={(value) => updateOuterBoxItem(record.key, 'subBox', value)}
          placeholder="Select sub box"
          style={{ width: '100%' }}
        >
          {subBoxTypes.map(type => (
            <Option key={type} value={type}>{type}</Option>
          ))}
        </Select>
      ),
    },
    {
      title: 'Weight (kg)',
      dataIndex: 'weight',
      key: 'weight',
      render: (text, record) => (
        <InputNumber
          value={text}
          onChange={(value) => updateOuterBoxItem(record.key, 'weight', value || 0)}
          min={0}
          step={0.01}
          precision={2}
          style={{ width: '100%' }}
          placeholder="0.00"
        />
      ),
    },
    {
      title: 'Qty',
      dataIndex: 'qty',
      key: 'qty',
      render: (text, record) => (
        <InputNumber
          value={text}
          onChange={(value) => updateOuterBoxItem(record.key, 'qty', value || 0)}
          min={0}
          style={{ width: '100%' }}
        />
      ),
    },
    {
      title: 'Action',
      key: 'action',
      render: (_, record) => (
        <Button
          danger
          icon={<DeleteOutlined />}
          onClick={() => removeOuterBoxItem(record.key)}
        />
      ),
    },
  ];

  // If form is submitted, show the final list view
  if (formSubmitted) {
    return (
      <div className="report-full-container">
        <Card
          title="Export Packing List - PFL"
          className="report-form-card"
          extra={
            <Space>
              <Button onClick={handleReset}>
                Create New
              </Button>
              <Button icon={<ArrowLeftOutlined />} onClick={onBack}>
                Back
              </Button>
            </Space>
          }
        >
          <div style={{ marginBottom: '20px', padding: '16px', background: '#f0f9ff', borderRadius: '8px' }}>
            <h3 style={{ margin: 0, color: '#0369a1' }}>✅ Form Submitted Successfully!</h3>
            <p style={{ margin: '8px 0 0 0', color: '#0369a1' }}>
              Your Master Data packing list has been saved to PFLMaster.xlsx
            </p>
          </div>
          </Card>
      </div>
    );
  }

  return (
    <div className="report-full-container">
      <Card
        title="Packing List - Export - PFL"
        className="report-form-card"
        extra={
          <Space>
            <Button icon={<ArrowLeftOutlined />} onClick={onBack}>
              Back
            </Button>
            <Button onClick={handleReset}>
              Start Over
            </Button>
          </Space>
        }
      >
        <Form
          form={form}
          layout="vertical"
          onFinish={handleSubmit}
        >
          <Space direction="vertical" size="middle" style={{ width: '100%' }}>
            {/* Reference Information */}
            <Card type="inner" title="01. Reference Information">
              <Row gutter={16}>
                <Col span={12}>
                  {/* Hidden field for customer_id */}
                  <Form.Item name="customer_id" hidden>
                    <Input type="hidden" />
                  </Form.Item>

                  <Form.Item
                    label="Customer Name"
                    name="customer_name"
                    rules={[{ required: true, message: 'Please select customer name' }]}
                  >
                    <Select
                      placeholder="Select customer name"
                      showSearch
                      filterOption={(input, option) =>
                        option.children.toLowerCase().indexOf(input.toLowerCase()) >= 0
                      }
                      onChange={(value, option) => {
                        // Extract customer_id from the data-customer-id attribute
                        const customerId = option['data-customer-id'];
                        console.log('Selected customer:', value, 'ID:', customerId);
                        // Set both customer_name and customer_id
                        form.setFieldsValue({
                          customer_name: value,
                          customer_id: parseInt(customerId)
                        });
                      }}
                    >
                      {customers.map(customer => (
                        <Option
                          key={customer.id}
                          value={customer.customer_name}
                          data-customer-id={customer.id}
                        >
                          {customer.customer_name}
                        </Option>
                      ))}
                    </Select>
                  </Form.Item>
                </Col>
                <Col span={12}>
                  <Form.Item
                    label="Reference No"
                    name="reference_no"
                    rules={[{ required: true, message: 'Please enter reference number' }]}
                  >
                    <Input placeholder="Enter reference number" />
                  </Form.Item>
                </Col>
              </Row>
            </Card>

            {/* Inner Box Details Table */}
            <Card 
              type="inner" 
              title="Inner Box Details"
              extra={
                <Button type="primary" icon={<PlusOutlined />} onClick={addInnerBoxItem}>
                  Add Inner Box
                </Button>
              }
            >
              <Table
                columns={innerBoxColumns}
                dataSource={innerBoxItems}
                pagination={false}
                size="small"
                locale={{ emptyText: 'No inner box items added yet. Click "Add Inner Box" to start.' }}
              />
            </Card>

            {/* Outer Box Details Table */}
            <Card 
              type="inner" 
              title="Outer Box Details"
              extra={
                <Button type="primary" icon={<PlusOutlined />} onClick={addOuterBoxItem}>
                  Add Outer Box
                </Button>
              }
            >
              <Table
                columns={outerBoxColumns}
                dataSource={outerBoxItems}
                pagination={false}
                size="small"
                locale={{ emptyText: 'No outer box items added yet. Click "Add Outer Box" to start.' }}
              />
            </Card>


            {/* Submit Button */}
            <div style={{ textAlign: 'center', marginTop: '20px' }}>
              <Button
                type="primary"
                htmlType="submit"
                loading={loading}
                size="large"
                style={{ minWidth: '200px' }}
              >
                Create Master Data
              </Button>
            </div>
          </Space>
        </Form>
      </Card>

      {/* Master Data View Section */}
      <Divider style={{ margin: '40px 0' }} />

      <Card
        title="Saved Master Data"
        className="report-form-card"
        extra={
          <Button
            icon={<ReloadOutlined />}
            onClick={fetchMasterData}
            loading={masterDataLoading}
          >
            Refresh
          </Button>
        }
      >
        <Table
          dataSource={masterDataList}
          loading={masterDataLoading}
          rowKey="master_id"
          pagination={{ pageSize: 10 }}
          expandable={{
            expandedRowKeys: expandedRowKeys,
            onExpandedRowsChange: (keys) => setExpandedRowKeys(keys),
            expandedRowRender: (record) => (
              <div style={{ padding: '16px', background: '#fafafa' }}>
                <Row gutter={16}>
                  <Col span={12}>
                    <h4>Inner Boxes ({record.inner_boxes.length})</h4>
                    {record.inner_boxes.length > 0 ? (
                      <Table
                        dataSource={record.inner_boxes}
                        rowKey="item_id"
                        size="small"
                        pagination={false}
                        columns={[
                          { title: 'Box Type', dataIndex: 'box_type', key: 'box_type' },
                          { title: 'Dimension', dataIndex: 'dimension', key: 'dimension' },
                          { title: 'Quantity', dataIndex: 'quantity', key: 'quantity' },
                        ]}
                      />
                    ) : (
                      <p style={{ color: '#999' }}>No inner boxes</p>
                    )}
                  </Col>
                  <Col span={12}>
                    <h4>Outer Boxes ({record.outer_boxes.length})</h4>
                    {record.outer_boxes.length > 0 ? (
                      <Table
                        dataSource={record.outer_boxes}
                        rowKey="item_id"
                        size="small"
                        pagination={false}
                        columns={[
                          { title: 'Box Type', dataIndex: 'box_type', key: 'box_type' },
                          { title: 'Dimension', dataIndex: 'dimension', key: 'dimension' },
                          { title: 'Sub Box', dataIndex: 'sub_box', key: 'sub_box' },
                          { title: 'Quantity', dataIndex: 'quantity', key: 'quantity' },
                          {
                            title: 'Weight (kg)',
                            dataIndex: 'weight',
                            key: 'weight',
                            render: (weight) => weight ? weight.toFixed(2) : '0.00'
                          },
                        ]}
                      />
                    ) : (
                      <p style={{ color: '#999' }}>No outer boxes</p>
                    )}
                  </Col>
                </Row>
              </div>
            ),
          }}
          columns={[
            {
              title: 'Customer Name',
              dataIndex: 'customer_name',
              key: 'customer_name',
              width: 200,
            },
            {
              title: 'Reference No',
              dataIndex: 'reference_no',
              key: 'reference_no',
              width: 200,
            },
            {
              title: 'Inner Boxes',
              key: 'inner_count',
              width: 120,
              align: 'center',
              render: (_, record) => (
                <Tag color="blue">{record.inner_boxes.length}</Tag>
              ),
            },
            {
              title: 'Outer Boxes',
              key: 'outer_count',
              width: 120,
              align: 'center',
              render: (_, record) => (
                <Tag color="green">{record.outer_boxes.length}</Tag>
              ),
            },
            {
              title: 'Created At',
              dataIndex: 'created_at',
              key: 'created_at',
              width: 180,
              render: (date) => date ? new Date(date).toLocaleString() : '-',
            },
            {
              title: 'Action',
              key: 'action',
              width: 150,
              align: 'center',
              render: (_, record) => (
                <Space>
                  <Button
                    type="link"
                    icon={<EyeOutlined />}
                    onClick={() => {
                      if (expandedRowKeys.includes(record.master_id)) {
                        setExpandedRowKeys(expandedRowKeys.filter(key => key !== record.master_id));
                      } else {
                        setExpandedRowKeys([...expandedRowKeys, record.master_id]);
                      }
                    }}
                  >
                    {expandedRowKeys.includes(record.master_id) ? 'Hide' : 'View'}
                  </Button>
                  <Popconfirm
                    title="Delete this master data?"
                    description="This will delete the master data and all associated items."
                    onConfirm={() => handleDeleteMasterData(record.master_id)}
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
          ]}
        />
      </Card>
    </div>
  );
};

export default ExportPFLDetailedForm;