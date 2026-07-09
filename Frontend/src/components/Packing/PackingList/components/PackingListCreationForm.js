import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { Card, Form, Input, Button, Space, message, Select, InputNumber, Row, Col, Table, Tag, Popconfirm } from 'antd';
import { ArrowLeftOutlined, PlusOutlined, DeleteOutlined, DownloadOutlined, DatabaseOutlined, ReloadOutlined } from '@ant-design/icons';
import { createPackingList, getMasterData, getForm01List, downloadFinalPackingList, deleteForm01 } from '../services/api';
import CreatingPackingListForm01 from './CreatingPackingListForm01';

const { Option } = Select;
const LAST_FORM01_STORAGE_KEY = 'packing:lastForm01Id';

const PackingListCreationForm = ({ selectedType, selectedDepartment, onBack, onReset, onSuccess }) => {
  const navigate = useNavigate();
  const [selectedForm, setSelectedForm] = useState(null);
  const [form01Entries, setForm01Entries] = useState([]);
  const [form01Loading, setForm01Loading] = useState(false);
  const [form01LoadError, setForm01LoadError] = useState(null);
  const [initialForm01Id, setInitialForm01Id] = useState(null);

  const loadForm01Entries = async () => {
    setForm01Loading(true);
    setForm01LoadError(null);
    try {
      const response = await getForm01List();
      if (response.success) {
        setForm01Entries(response.data || []);
      } else {
        setForm01Entries([]);
        setForm01LoadError(response.message || 'Failed to load Form 01 list');
        message.error('Failed to load Form 01 entries');
      }
    } catch (error) {
      console.error('Error loading Form 01 entries:', error);
      setForm01Entries([]);
      const isNetwork = !error.response;
      setForm01LoadError(
        isNetwork
          ? 'Cannot reach the backend API. Start the server: uvicorn main:app --host 127.0.0.1 --port 8010'
          : (error.response?.data?.detail || 'Failed to load Form 01 entries')
      );
      message.error(isNetwork ? 'Backend not running — cannot load Form 01 list' : 'Failed to load Form 01 entries');
    } finally {
      setForm01Loading(false);
    }
  };

  useEffect(() => {
    loadForm01Entries();
  }, []);

  const handleFormClose = () => {
    setSelectedForm(null);
    setInitialForm01Id(null);
    loadForm01Entries();
  };

  const handleFormSuccess = () => {
    setSelectedForm(null);
    setInitialForm01Id(null);
    loadForm01Entries();
    if (onSuccess) onSuccess();
  };

  const handleStartNewForm = () => {
    setInitialForm01Id(null);
    setSelectedForm('form01');
  };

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

  const handleContinueForm = async (form01Id, record = null) => {
    try {
      // If E Number or Date is empty, always go to form to fill them in (allow Final Table first, fix data later)
      const hasEmptyData = record && (!record.e_number || !record.date);
      if (hasEmptyData) {
        setInitialForm01Id(form01Id);
        setSelectedForm('form01');
        return;
      }

      // Check work order completion status before navigating
      const apiBaseUrl = getApiBaseUrl();
      const response = await fetch(`${apiBaseUrl}/form01/${form01Id}/workorder-status`);

      if (response.ok) {
        const result = await response.json();

        if (result.success && result.data) {
          const { completed } = result.data;

          if (completed) {
            message.info('Work orders are already completed. Opening Final Table view...');
            handleOpenFinalTable(form01Id);
          } else {
            setInitialForm01Id(form01Id);
            setSelectedForm('form01');
          }
        } else {
          message.error('Failed to check work order status');
        }
      } else {
        message.error('Failed to check work order status');
      }
    } catch (error) {
      console.error('Error checking work order status:', error);
      message.error('Failed to check work order status');
    }
  };

  const handleOpenFinalTable = (form01Id) => {
    if (typeof window !== 'undefined') {
      window.localStorage.setItem(LAST_FORM01_STORAGE_KEY, String(form01Id));
    }
    navigate(`/packing-list-final?form01=${form01Id}`);
  };

  const handleDownloadExcel = async (form01Id) => {
    try {
      const blob = await downloadFinalPackingList(form01Id);
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `Packing_List_Form01_${form01Id}.xlsx`;
      document.body.appendChild(a);
      a.click();
      window.URL.revokeObjectURL(url);
      document.body.removeChild(a);
      message.success('Excel download started');
      loadForm01Entries();
    } catch (error) {
      message.error('Failed to download Excel: ' + (error.response?.data?.detail || error.message));
    }
  };

  const handleDeleteForm01 = async (form01Id) => {
    try {
      const response = await deleteForm01(form01Id);
      if (response.success) {
        message.success(response.message || `Form 01 #${form01Id} deleted`);
        loadForm01Entries();
      } else {
        message.error(response.message || 'Failed to delete Form 01');
      }
    } catch (error) {
      message.error('Failed to delete: ' + (error.response?.data?.detail || error.message));
    }
  };

  // If a form is selected, render that form
  if (selectedForm === 'form01') {
    return (
      <CreatingPackingListForm01
        initialForm01Id={initialForm01Id}
        onBack={handleFormClose}
        onSuccess={handleFormSuccess}
      />
    );
  }

  // If no form selected, show Form 01 table
  if (!selectedForm) {
    const formatDate = (value) => (value ? new Date(value).toLocaleDateString() : '-');
    const formatDateTime = (value) => (value ? new Date(value).toLocaleString() : '-');

    const columns = [
      {
        title: 'ID',
        dataIndex: 'id',
        key: 'id',
        width: 80,
        render: (text) => text ?? '-',
      },
      {
        title: 'E Number',
        dataIndex: 'e_number',
        key: 'e_number',
        render: (text) => text || '-',
      },
      {
        title: 'Date',
        dataIndex: 'date',
        key: 'date',
        render: (value) => formatDate(value),
      },
      {
        title: 'Customer Name',
        dataIndex: 'customer_name',
        key: 'customer_name',
        render: (text) => text || '-',
      },
      {
        title: 'Created At',
        dataIndex: 'created_at',
        key: 'created_at',
        render: (value) => formatDateTime(value),
      },
      {
        title: 'Status',
        dataIndex: 'status',
        key: 'status',
        render: (status) => {
          if (!status) return <Tag>Pending</Tag>;
          if (status === 'Complete' || status === 'Completed') {
            return <Tag color="green">Complete</Tag>;
          }
          if (status === 'CS Pending, Production Pending') {
            return (
              <Space size={4}>
                <Tag color="orange">CS Pending</Tag>
                <Tag color="blue">Production Pending</Tag>
              </Space>
            );
          }
          const colorMap = { 'CS Pending': 'orange', 'Production Pending': 'blue' };
          return <Tag color={colorMap[status] || 'default'}>{status}</Tag>;
        },
      },
      {
        title: 'Actions',
        key: 'actions',
        render: (_, record) => {
          const isComplete = record.status === 'Complete' || record.status === 'Completed';
          const hasEmptyData = !record.e_number || !record.date;
          const showEdit = !isComplete || hasEmptyData;
          return (
            <Space size="small" wrap>
              {showEdit && (
                <Button size="small" onClick={() => handleContinueForm(record.id, record)}>
                  Edit
                </Button>
              )}
              <Button
                size="small"
                type="primary"
                ghost
                onClick={() => handleOpenFinalTable(record.id)}
              >
                Final Table
              </Button>
              {isComplete && (
                <Button
                  size="small"
                  icon={<DownloadOutlined />}
                  onClick={() => handleDownloadExcel(record.id)}
                >
                  Download Excel
                </Button>
              )}
              <Popconfirm
                title="Delete this Form 01?"
                description="This permanently removes the form and all related work order, CTN, and final packing list data. This cannot be undone."
                okText="Delete"
                cancelText="Cancel"
                okButtonProps={{ danger: true }}
                onConfirm={() => handleDeleteForm01(record.id)}
              >
                <Button
                  size="small"
                  danger
                  icon={<DeleteOutlined />}
                  title="Delete Form 01 and all related data"
                />
              </Popconfirm>
            </Space>
          );
        },
      },
    ];

    return (
      <div className="report-full-container">
        <Card
          title="Creating Packing List - Form 01"
          className="report-form-card"
          extra={
            <Space>
              <Button icon={<ArrowLeftOutlined />} onClick={onBack}>
                Back
              </Button>
              <Button
                icon={<ReloadOutlined />}
                onClick={loadForm01Entries}
                loading={form01Loading}
              >
                Refresh
              </Button>
              <Button
                type="primary"
                icon={<PlusOutlined />}
                onClick={handleStartNewForm}
              >
                New Form
              </Button>
            </Space>
          }
        >
          <Table
            rowKey="id"
            columns={columns}
            dataSource={form01Entries}
            loading={form01Loading}
            pagination={{ pageSize: 8 }}
            locale={{
              emptyText: form01LoadError || 'No Form 01 entries found. Click "New Form" to create one.',
            }}
          />
        </Card>
      </div>
    );
  }

  // Original form (kept for backward compatibility)
  return <OriginalPackingListCreationForm
    selectedType={selectedType}
    selectedDepartment={selectedDepartment}
    onBack={onBack}
    onReset={onReset}
    onSuccess={onSuccess}
  />;
};

const OriginalPackingListCreationForm = ({ selectedType, selectedDepartment, onBack, onReset, onSuccess }) => {
  const [form] = Form.useForm();
  const [loading, setLoading] = useState(false);
  const [formSubmitted, setFormSubmitted] = useState(false);
  const [submittedData, setSubmittedData] = useState(null);
  const [masterData, setMasterData] = useState([]);
  const [selectedMasterData, setSelectedMasterData] = useState(null);
  const [packingItems, setPackingItems] = useState([]);

  // Load master data when component mounts
  useEffect(() => {
    loadMasterData();
  }, []);

  const loadMasterData = async () => {
    try {
      const response = await getMasterData();
      if (response.success) {
        setMasterData(response.data || []);
      }
    } catch (error) {
      console.error('Error loading master data:', error);
      message.error('Failed to load master data');
    }
  };

  // Add packing item based on master data
  const addPackingItem = () => {
    if (!selectedMasterData) {
      message.warning('Please select master data first');
      return;
    }

    const newItem = {
      key: Date.now(),
      productReference: selectedMasterData.product_reference,
      customerName: selectedMasterData.customer_name,
      quantity: 0,
      unit: 'Pcs',
      description: '',
      // Copy master data quantities
      innerBoxQuantities: { ...selectedMasterData.inner_box_quantities },
      outerBoxQuantities: { ...selectedMasterData.outer_box_quantities }
    };
    setPackingItems([...packingItems, newItem]);
  };

  // Update packing item
  const updatePackingItem = (key, field, value) => {
    setPackingItems(packingItems.map(item => 
      item.key === key ? { ...item, [field]: value } : item
    ));
  };

  // Remove packing item
  const removePackingItem = (key) => {
    setPackingItems(packingItems.filter(item => item.key !== key));
  };

  const handleSubmit = async (values) => {
    if (packingItems.length === 0) {
      message.error('Please add at least one packing item');
      return;
    }

    setLoading(true);
    try {
      // Convert packing items to the format expected by the API
      const items = packingItems.map(item => ({
        item_name: item.productReference,
        quantity: item.quantity,
        unit: item.unit,
        description: item.description,
        // Include master data reference
        master_data_reference: item.productReference,
        customer_name: item.customerName
      }));

      const packingListPayload = {
        customer_name: values.customer_name || '',
        reference_no: values.reference_no || '',
        department: selectedDepartment,
        type: selectedType,
        remarks: values.remarks || null,
        created_by: 'system',
        items: items,
        // Link to master data
        master_data_linked: true,
        master_data_items: packingItems.map(item => ({
          product_reference: item.productReference,
          quantities_used: {
            inner_box: item.innerBoxQuantities,
            outer_box: item.outerBoxQuantities
          }
        }))
      };

      const response = await createPackingList(packingListPayload);

      if (response.success) {
        message.success('Packing list created successfully and linked to master data!');
        setFormSubmitted(true);
        setSubmittedData({
          customerName: values.customer_name,
          referenceNo: values.reference_no,
          packingItems: packingItems,
          masterDataLinked: true,
          remarks: values.remarks
        });
      }
    } catch (error) {
      message.error('Failed to create packing list');
    } finally {
      setLoading(false);
    }
  };

  const handleReset = () => {
    setFormSubmitted(false);
    setSubmittedData(null);
    form.resetFields();
    setPackingItems([]);
    setSelectedMasterData(null);
  };

  // Packing items table columns
  const packingColumns = [
    {
      title: 'Product Reference',
      dataIndex: 'productReference',
      key: 'productReference',
      render: (text) => (
        <div>
          <strong>{text}</strong>
          <br />
          <small style={{ color: '#666' }}>From Master Data</small>
        </div>
      ),
    },
    {
      title: 'Customer',
      dataIndex: 'customerName',
      key: 'customerName',
    },
    {
      title: 'Quantity',
      dataIndex: 'quantity',
      key: 'quantity',
      render: (text, record) => (
        <InputNumber
          value={text}
          onChange={(value) => updatePackingItem(record.key, 'quantity', value || 0)}
          min={0}
          style={{ width: '100%' }}
        />
      ),
    },
    {
      title: 'Unit',
      dataIndex: 'unit',
      key: 'unit',
      render: (text, record) => (
        <Input
          value={text}
          onChange={(e) => updatePackingItem(record.key, 'unit', e.target.value)}
          placeholder="e.g., Pcs, Kg"
        />
      ),
    },
    {
      title: 'Description',
      dataIndex: 'description',
      key: 'description',
      render: (text, record) => (
        <Input
          value={text}
          onChange={(e) => updatePackingItem(record.key, 'description', e.target.value)}
          placeholder="Item description"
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
          onClick={() => removePackingItem(record.key)}
        />
      ),
    },
  ];

  // If form is submitted, show the final list view
  if (formSubmitted) {
    return (
      <div className="report-full-container">
        <Card
          title="Packing List Created Successfully"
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
            <h3 style={{ margin: 0, color: '#0369a1' }}>✅ Packing List Created!</h3>
            <p style={{ margin: '8px 0 0 0', color: '#0369a1' }}>
              Your packing list has been created and linked to master data
            </p>
          </div>

          <Card title="Packing List Summary" type="inner">
            <Row gutter={16}>
              <Col span={8}>
                <strong>Customer:</strong> {submittedData?.customerName}
              </Col>
              <Col span={8}>
                <strong>Reference:</strong> {submittedData?.referenceNo}
              </Col>
              <Col span={8}>
                <strong>Items Count:</strong> {submittedData?.packingItems?.length || 0} items
              </Col>
            </Row>
            <div style={{ marginTop: '16px' }}>
              <strong>Master Data Linked:</strong> ✅ Yes
            </div>
            {submittedData?.remarks && (
              <div style={{ marginTop: '16px' }}>
                <strong>Remarks:</strong> {submittedData.remarks}
              </div>
            )}
          </Card>
        </Card>
      </div>
    );
  }

  return (
    <div className="report-full-container">
      <Card
        title="Create Packing List - Linked to Master Data"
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
            {/* Basic Information */}
            <Card type="inner" title="Basic Information">
              <Row gutter={16}>
                <Col span={12}>
                  <Form.Item
                    label="Customer Name"
                    name="customer_name"
                    rules={[{ required: true, message: 'Please enter customer name' }]}
                  >
                    <Input placeholder="Enter customer name" />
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

            {/* Master Data Selection */}
            <Card type="inner" title="Master Data Selection" extra={<DatabaseOutlined />}>
              <Row gutter={16}>
                <Col span={24}>
                  <div style={{ marginBottom: '16px' }}>
                    <strong>Select Master Data to Link:</strong>
                  </div>
                  <Select
                    placeholder="Select master data product reference"
                    style={{ width: '100%' }}
                    value={selectedMasterData?.product_reference}
                    onChange={(value) => {
                      const master = masterData.find(item => item.product_reference === value);
                      setSelectedMasterData(master);
                    }}
                  >
                    {masterData.map((item) => (
                      <Option key={item.product_reference} value={item.product_reference}>
                        {item.product_reference} - {item.customer_name}
                      </Option>
                    ))}
                  </Select>
                </Col>
              </Row>
              
              {selectedMasterData && (
                <div style={{ marginTop: '16px', padding: '12px', background: '#f6ffed', borderRadius: '6px' }}>
                  <h4 style={{ margin: '0 0 8px 0' }}>Selected Master Data:</h4>
                  <Row gutter={16}>
                    <Col span={8}>
                      <strong>Product Reference:</strong> {selectedMasterData.product_reference}
                    </Col>
                    <Col span={8}>
                      <strong>Customer:</strong> {selectedMasterData.customer_name}
                    </Col>
                    <Col span={8}>
                      <strong>Department:</strong> {selectedMasterData.department}
                    </Col>
                  </Row>
                </div>
              )}
            </Card>

            {/* Packing Items */}
            <Card 
              type="inner" 
              title="Packing Items (Linked to Master Data)"
              extra={
                <Button 
                  type="primary" 
                  icon={<PlusOutlined />} 
                  onClick={addPackingItem}
                  disabled={!selectedMasterData}
                >
                  Add Item from Master Data
                </Button>
              }
            >
              <Table
                columns={packingColumns}
                dataSource={packingItems}
                pagination={false}
                size="small"
                locale={{ 
                  emptyText: selectedMasterData 
                    ? 'No packing items added yet. Click "Add Item from Master Data" to start.'
                    : 'Please select master data first to add packing items.'
                }}
              />
            </Card>

            {/* Additional Information */}
            <Card type="inner" title="Additional Information">
              <Form.Item label="Remarks" name="remarks">
                <Input.TextArea rows={4} placeholder="Enter any additional remarks or notes" />
              </Form.Item>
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
                Create Packing List
              </Button>
            </div>
          </Space>
        </Form>
      </Card>
    </div>
  );
};

export default PackingListCreationForm;
