import React, { useState, useEffect, useCallback } from 'react';
import { useNavigate } from 'react-router-dom';
import { Card, Form, Input, Button, Space, message, Select, DatePicker, Row, Col, Upload, Table, Tag } from 'antd';
import { ArrowLeftOutlined, SaveOutlined, UploadOutlined, DeleteOutlined, DownloadOutlined } from '@ant-design/icons';
import * as XLSX from 'xlsx';
import dayjs from 'dayjs';
import {
  getCustomers,
  getWorkorderDetails,
  createForm01,
  updateForm01,
  confirmWorkorders,
  getForm01ById,
  getConfirmedWorkorders,
} from '../services/api';

const { Option } = Select;

const LAST_FORM01_STORAGE_KEY = 'packing:lastForm01Id';

const CreatingPackingListForm01 = ({ onBack, onSuccess, initialForm01Id = null }) => {
  const [form] = Form.useForm();
  const navigate = useNavigate();
  const [loading, setLoading] = useState(false);
  const [customers, setCustomers] = useState([]);
  const [workOrderNumbers, setWorkOrderNumbers] = useState([]);
  const [workOrderDetails, setWorkOrderDetails] = useState([]);
  const [showConfirmation, setShowConfirmation] = useState(false);
  const [form01Id, setForm01Id] = useState(null);
  const [confirmLoading, setConfirmLoading] = useState(false);
  const [loadingExistingWorkorders, setLoadingExistingWorkorders] = useState(false);

  // Fetch customers on component mount
  useEffect(() => {
    const loadCustomers = async () => {
      try {
        const response = await getCustomers();
        if (response && response.success) {
          setCustomers(response.data || []);
        }
      } catch (error) {
        console.error('Error fetching customers:', error);
        message.error('Error loading customers: ' + (error.response?.data?.detail || error.message));
      }
    };
    loadCustomers();
  }, []);

  const handleCustomerChange = (value, option) => {
    const customerId = option['data-customer-id'];
    const customerAddress = option['data-customer-address'];
    form.setFieldsValue({
      customer_id: parseInt(customerId),
      customer_name: value,
      customer_address: customerAddress // Auto-fill the address from customers table (for display only)
    });
  };

  // Fetch work order details from visitorpass database
  const fetchWorkOrderDetails = async (workorderNumbers) => {
    try {
      const result = await getWorkorderDetails(workorderNumbers);
      if (result && result.success) {
        setWorkOrderDetails(result.data || []);
        console.log('📦 Work Order Details:', result.data);
      } else {
        message.error('Failed to fetch work order details');
      }
    } catch (error) {
      console.error('Error fetching work order details:', error);
      message.error('Failed to fetch work order details');
    }
  };

  const loadExistingWorkorders = useCallback(async (formId) => {
    setLoadingExistingWorkorders(true);
    try {
      setForm01Id(formId);
      let confirmedItems = [];

      try {
        const confirmedResult = await getConfirmedWorkorders(formId);
        if (confirmedResult && confirmedResult.success && Array.isArray(confirmedResult.data) && confirmedResult.data.length) {
          confirmedItems = confirmedResult.data;
        }
      } catch (error) {
        console.warn('No confirmed work orders yet:', error);
      }

      const formResult = await getForm01ById(formId);
      if (!formResult || !formResult.success || !formResult.data) {
        throw new Error('Form 01 details not found');
      }
      const data = formResult.data;

      // If E Number or Date is empty, show form to fill them in (allow Final Table first, fix data later)
      const hasEmptyData = !data.e_number || !data.date;
      if (hasEmptyData) {
        form.setFieldsValue({
          customer_id: data.customer_id,
          customer_name: data.customer_name,
          customer_address: data.customer_address,
          e_number: data.e_number,
          date: data.date ? dayjs(data.date) : null,
          shipping_mode: data.shipping_mode,
          vessel_date: data.vessel_date ? dayjs(data.vessel_date) : null,
          vessel_name: data.vessel_name,
          delivery_terms: data.delivery_terms,
          payment_terms: data.payment_terms,
        });
        // Show existing Work Order Numbers in update mode
        const numbers = (data.workorder_numbers || []).filter(Boolean);
        if (numbers.length) {
          setWorkOrderNumbers(
            numbers.map((no, idx) => ({
              key: `existing-${idx}`,
              workorder_no: no,
            }))
          );
        }
        setShowConfirmation(false);
        return;
      }

      if (confirmedItems.length) {
        setWorkOrderDetails(confirmedItems);
        setShowConfirmation(true);
        return;
      }

      form.setFieldsValue({
        customer_id: data.customer_id,
        customer_name: data.customer_name,
        customer_address: data.customer_address,
        e_number: data.e_number,
        date: data.date ? dayjs(data.date) : null,
        shipping_mode: data.shipping_mode,
        vessel_date: data.vessel_date ? dayjs(data.vessel_date) : null,
        vessel_name: data.vessel_name,
        delivery_terms: data.delivery_terms,
        payment_terms: data.payment_terms,
      });

      const numbers = (data.workorder_numbers || []).filter(Boolean);
      if (!numbers.length) {
        message.warning('No work order numbers were saved with this Form 01.');
        if (onBack) onBack();
        return;
      }

      setWorkOrderNumbers(
        numbers.map((no, idx) => ({
          key: `existing-${idx}`,
          workorder_no: no,
        }))
      );

      await fetchWorkOrderDetails(numbers);
      setShowConfirmation(true);
    } catch (error) {
      console.error('Error loading existing work orders:', error);
      message.error('Failed to load saved work order data');
      if (onBack) onBack();
    } finally {
      setLoadingExistingWorkorders(false);
    }
  }, [form, onBack]);

  useEffect(() => {
    if (initialForm01Id) {
      setForm01Id(initialForm01Id);
      loadExistingWorkorders(initialForm01Id);
    }
  }, [initialForm01Id, loadExistingWorkorders]);

  // Handle Excel file upload for Work Order Numbers
  const handleExcelUpload = (file) => {
    const reader = new FileReader();

    reader.onload = (e) => {
      try {
        const data = new Uint8Array(e.target.result);
        const workbook = XLSX.read(data, { type: 'array' });
        const sheetName = workbook.SheetNames[0];
        const worksheet = workbook.Sheets[sheetName];
        const jsonData = XLSX.utils.sheet_to_json(worksheet);

        console.log('📊 Excel Data:', jsonData);
        console.log('📋 Available columns:', jsonData.length > 0 ? Object.keys(jsonData[0]) : 'No data');

        // Extract work order numbers from the Excel file
        const workOrders = jsonData
          .map((row, index) => {
            // Try different possible column names (case-insensitive)
            const columnNames = Object.keys(row);
            console.log(`Row ${index + 1} columns:`, columnNames);

            // Find the column that contains "workorder" or "wo" (case-insensitive)
            const woColumnName = columnNames.find(col =>
              col.toLowerCase().includes('workorder') ||
              col.toLowerCase().includes('wo') ||
              col.toLowerCase() === 'workorderno' ||
              col.toLowerCase() === 'work order no'
            );

            const woNumber = woColumnName ? row[woColumnName] : null;
            console.log(`Row ${index + 1} - Found column: ${woColumnName}, Value: ${woNumber}`);

            if (woNumber) {
              return {
                key: index,
                workorder_no: String(woNumber).trim()
              };
            }
            return null;
          })
          .filter(item => item !== null);

        if (workOrders.length === 0) {
          const availableColumns = jsonData.length > 0 ? Object.keys(jsonData[0]).join(', ') : 'none';
          message.error(`No work order numbers found. Available columns: ${availableColumns}. Please ensure the column contains "workorder" or "wo" in its name.`);
          return false;
        }

        setWorkOrderNumbers(workOrders);
        message.success(`Successfully loaded ${workOrders.length} work order numbers`);
      } catch (error) {
        console.error('Error reading Excel file:', error);
        message.error('Failed to read Excel file. Please ensure it is a valid Excel file.');
      }
    };

    reader.readAsArrayBuffer(file);
    return false; // Prevent default upload behavior
  };

  // Remove a work order number from the list
  const handleRemoveWorkOrder = (key) => {
    setWorkOrderNumbers(workOrderNumbers.filter(item => item.key !== key));
    message.success('Work order number removed');
  };

  // Download Excel template
  const handleDownloadTemplate = () => {
    // Create a link to download the template from the backend
    const link = document.createElement('a');
    link.href = '/Packinglist.xlsx'; // This will be served from Backend folder
    link.download = 'Packinglist_Template.xlsx';
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    message.success('Template download started');
  };

  const handleSubmit = async (values) => {
    // When editing existing form (fixing E Number/Date), work order numbers not required
    if (!form01Id && workOrderNumbers.length === 0) {
      message.error('Please upload work order numbers via Excel file');
      return;
    }

    setLoading(true);
    try {
      // Update existing Form 01 (E Number, Date, etc.)
      if (form01Id) {
        const updatePayload = {
          customer_id: values.customer_id ? parseInt(values.customer_id) : null,
          customer_name: values.customer_name || '',
          e_number: values.e_number || null,
          date: values.date ? values.date.format('YYYY-MM-DD') : null,
          shipping_mode: values.shipping_mode || null,
          vessel_date: values.vessel_date ? values.vessel_date.format('YYYY-MM-DD') : null,
          vessel_name: values.vessel_name || null,
          delivery_terms: values.delivery_terms || null,
          payment_terms: values.payment_terms || null,
        };
        const result = await updateForm01(form01Id, updatePayload);
        if (result && result.success) {
          message.success('Form 01 updated successfully!');
          if (onSuccess) onSuccess();
          if (onBack) onBack();
        } else {
          message.error(result?.message || 'Failed to update Form 01');
        }
        return;
      }

      // Create new Form 01
      const payload = {
        customer_id: values.customer_id ? parseInt(values.customer_id) : null,
        customer_name: values.customer_name || '',
        customer_address: values.customer_address || null,
        e_number: values.e_number || null,
        workorder_numbers: workOrderNumbers.map(wo => wo.workorder_no),
        date: values.date ? values.date.format('YYYY-MM-DD') : null,
        shipping_mode: values.shipping_mode || null,
        vessel_date: values.vessel_date ? values.vessel_date.format('YYYY-MM-DD') : null,
        vessel_name: values.vessel_name || null,
        delivery_terms: values.delivery_terms || null,
        payment_terms: values.payment_terms || null,
        created_by: 'system',
        items: []
      };

      console.log('📤 Sending payload:', payload);

      const result = await createForm01(payload);
      console.log('✅ Success:', result);

      if (result && result.form01_id) {
        message.success('Form 01 created successfully!');

        setForm01Id(result.form01_id);
        if (typeof window !== 'undefined') {
          window.localStorage.setItem(LAST_FORM01_STORAGE_KEY, String(result.form01_id));
        }

        await fetchWorkOrderDetails(workOrderNumbers.map(wo => wo.workorder_no));
        setShowConfirmation(true);
      } else {
        const errorData = result || {};
        console.error('❌ Backend validation error:', errorData);

        // Show detailed error message
        let errorMessage = 'Failed to create Form 01';
        if (errorData.detail && Array.isArray(errorData.detail)) {
          errorMessage = errorData.detail.map(err => `${err.loc?.join('.')} - ${err.msg}`).join(', ');
        } else if (errorData.detail) {
          errorMessage = errorData.detail;
        }

        message.error(errorMessage);
      }
    } catch (error) {
      console.error('Error creating Form 01:', error);
      const errMsg = error.response?.data?.detail || error.message;
      message.error(Array.isArray(errMsg) ? errMsg.map(e => e.msg).join(', ') : errMsg || 'Failed to create Form 01');
    } finally {
      setLoading(false);
    }
  };

  // Handle confirm button click
  const handleConfirm = async () => {
    setConfirmLoading(true);
    const hide = message.loading('Saving work order details...', 0);
    try {
      const result = await confirmWorkorders(form01Id, workOrderDetails);
      if (result && result.success) {
        message.success(result.message || 'Work order items confirmed successfully!');

        // Reset form and go back
        form.resetFields();
        setWorkOrderNumbers([]);
        setWorkOrderDetails([]);
        setShowConfirmation(false);

        if (typeof window !== 'undefined' && (form01Id || initialForm01Id)) {
          const targetId = form01Id || initialForm01Id;
          window.localStorage.setItem(LAST_FORM01_STORAGE_KEY, String(targetId));
          navigate(`/packing-list-final?form01=${targetId}`);
        } else {
          navigate('/packing-list-final');
        }

        if (onSuccess) {
          onSuccess();
        }
      } else {
        message.error(result?.message || 'Failed to confirm work order items');
      }
    } catch (error) {
      console.error('Error confirming work order items:', error);
      message.error(error.response?.data?.detail || 'Failed to confirm work order items');
    } finally {
      hide();
      setConfirmLoading(false);
    }
  };

  // Handle cancel confirmation
  const handleCancelConfirmation = () => {
    setShowConfirmation(false);
    setWorkOrderDetails([]);
    form.resetFields();
    setWorkOrderNumbers([]);
    setForm01Id(null);
    if (initialForm01Id && onBack) {
      onBack();
    }
  };

  if (loadingExistingWorkorders) {
    return (
      <div className="report-full-container">
        <Card className="report-form-card">
          <p>Loading saved work order data...</p>
        </Card>
      </div>
    );
  }

  // If showing confirmation view, render the work order details table
  if (showConfirmation) {
    return (
      <div className="report-full-container">
        <Card
          title="Confirm Work Order Details"
          className="report-form-card"
          extra={
            <Space>
              <Button onClick={handleCancelConfirmation}>
                Cancel
              </Button>
              <Button
                type="primary"
                onClick={handleConfirm}
                loading={confirmLoading}
                icon={<SaveOutlined />}
              >
                Confirm & Save
              </Button>
            </Space>
          }
        >
          <Table
            dataSource={(() => {
              // Helper function to normalize size names (remove trailing slashes and pipes)
              const normalizeSize = (size) => {
                if (!size) return '';
                return String(size).trim().replace(/[\/|]+$/, '');
              };

              // Group work order details by work order number and create size columns
              const grouped = {};

              workOrderDetails.forEach(item => {
                const woNo = item.workorderno;
                const rawSize = item.size_no;
                const normalizedSize = normalizeSize(rawSize);

                if (!grouped[woNo]) {
                  grouped[woNo] = {
                    workorderno: item.workorderno,
                    header_id: item.header_id,
                    ponumber: item.ponumber,
                    salesorderno: item.salesorderno,
                    product_code: item.product_code,
                    wo_color: item.wo_color,
                  };
                }

                // Add size as a property with its quantity (aggregate if duplicate)
                if (normalizedSize) {
                  grouped[woNo][normalizedSize] = (grouped[woNo][normalizedSize] || 0) + (item.wo_quantity || 0);
                }
              });

              return Object.values(grouped);
            })()}
            rowKey={(record) => record.workorderno}
            pagination={{ pageSize: 20 }}
            scroll={{ x: 1500 }}
            columns={[
              {
                title: 'Work Order No',
                dataIndex: 'workorderno',
                key: 'workorderno',
                fixed: 'left',
                width: 150,
              },
              {
                title: 'Product Code',
                dataIndex: 'product_code',
                key: 'product_code',
                width: 120,
              },
              {
                title: 'Color',
                dataIndex: 'wo_color',
                key: 'wo_color',
                width: 100,
              },
              // Dynamic size columns
              ...(() => {
                // Helper function to normalize size names
                const normalizeSize = (size) => {
                  if (!size) return '';
                  return String(size).trim().replace(/[\/|]+$/, '');
                };

                // Get all unique normalized sizes from workOrderDetails
                const sizesSet = new Set();
                workOrderDetails.forEach(item => {
                  const normalized = normalizeSize(item.size_no);
                  if (normalized) sizesSet.add(normalized);
                });

                // Define size priority for sorting
                const sizePriority = ['XXS', 'XS', 'S', 'M', 'L', 'XL', 'XXL', '3XL', '4XL', '5XL'];
                const sizes = Array.from(sizesSet).sort((a, b) => {
                  const aIndex = sizePriority.indexOf(a);
                  const bIndex = sizePriority.indexOf(b);
                  if (aIndex !== -1 && bIndex !== -1) return aIndex - bIndex;
                  if (aIndex !== -1) return -1;
                  if (bIndex !== -1) return 1;
                  return a.localeCompare(b);
                });

                return sizes.map(size => ({
                  title: size,
                  dataIndex: size,
                  key: `size_${size}`,
                  width: 100,
                  align: 'right',
                  render: (qty) => qty || 0,
                }));
              })(),
            ]}
          />
        </Card>
      </div>
    );
  }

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
          </Space>
        }
      >
        <Form
          form={form}
          layout="vertical"
          onFinish={handleSubmit}
        >
          <Space direction="vertical" size="middle" style={{ width: '100%' }}>
            {/* Customer Information */}
            <Card type="inner" title="Customer Information">
              <Row gutter={16}>
                <Col span={12}>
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
                      onChange={handleCustomerChange}
                    >
                      {customers.map(customer => (
                        <Option
                          key={customer.id}
                          value={customer.customer_name}
                          data-customer-id={customer.id}
                          data-customer-address={customer.address}
                        >
                          {customer.customer_name}
                        </Option>
                      ))}
                    </Select>
                  </Form.Item>
                </Col>
                <Col span={12}>
                  <Form.Item
                    label="Customer Address (Display Only - Not Saved)"
                    name="customer_address"
                  >
                    <Input disabled placeholder="Address from customer data" />
                  </Form.Item>
                </Col>
              </Row>
            </Card>

            {/* Order Information */}
            <Card type="inner" title="Order Information">
              <Row gutter={16}>
                <Col span={8}>
                  <Form.Item
                    label="E-Number"
                    name="e_number"
                  >
                    <Input placeholder="Enter E-Number" />
                  </Form.Item>
                </Col>
                <Col span={8}>
                  <Form.Item
                    label="Date"
                    name="date"
                  >
                    <DatePicker style={{ width: '100%' }} format="YYYY-MM-DD" />
                  </Form.Item>
                </Col>
                <Col span={8}>
                  <Form.Item
                    label="Shipping Mode"
                    name="shipping_mode"
                  >
                    <Select placeholder="Select shipping mode">
                      <Option value="Sea">Sea</Option>
                      <Option value="Air">Air</Option>
                      <Option value="Courier">Courier</Option>
                    </Select>
                  </Form.Item>
                </Col>
              </Row>

              {/* Work Order Numbers Upload Section */}
              <Row gutter={16}>
                <Col span={24}>
                  <Form.Item label="Work Order Numbers (Bulk Upload)">
                    <Space direction="vertical" style={{ width: '100%' }}>
                      <Space style={{ width: '100%' }}>
                        <Button
                          icon={<DownloadOutlined />}
                          onClick={handleDownloadTemplate}
                          type="primary"
                          ghost
                        >
                          Download Template
                        </Button>
                        <Upload
                          accept=".xlsx,.xls"
                          beforeUpload={handleExcelUpload}
                          showUploadList={false}
                        >
                          <Button icon={<UploadOutlined />} type="dashed">
                            Upload Excel File
                          </Button>
                        </Upload>
                      </Space>

                      {workOrderNumbers.length > 0 && (
                        <Card
                          size="small"
                          title={
                            <Space>
                              <Tag color="blue">{workOrderNumbers.length} Work Orders Loaded</Tag>
                            </Space>
                          }
                        >
                          <Table
                            dataSource={workOrderNumbers}
                            pagination={{ pageSize: 5 }}
                            size="small"
                            columns={[
                              {
                                title: '#',
                                key: 'index',
                                width: 60,
                                render: (text, record, index) => index + 1
                              },
                              {
                                title: 'Work Order Number',
                                dataIndex: 'workorder_no',
                                key: 'workorder_no',
                              },
                              {
                                title: 'Action',
                                key: 'action',
                                width: 100,
                                render: (text, record) => (
                                  <Button
                                    type="link"
                                    danger
                                    size="small"
                                    icon={<DeleteOutlined />}
                                    onClick={() => handleRemoveWorkOrder(record.key)}
                                  >
                                    Remove
                                  </Button>
                                ),
                              },
                            ]}
                          />
                        </Card>
                      )}
                    </Space>
                  </Form.Item>
                </Col>
              </Row>
            </Card>

            {/* Vessel Information */}
            <Card type="inner" title="Vessel Information">
              <Row gutter={16}>
                <Col span={12}>
                  <Form.Item
                    label="Vessel Date"
                    name="vessel_date"
                  >
                    <DatePicker style={{ width: '100%' }} format="YYYY-MM-DD" />
                  </Form.Item>
                </Col>
                <Col span={12}>
                  <Form.Item
                    label="Vessel Name"
                    name="vessel_name"
                  >
                    <Input placeholder="Enter vessel name" />
                  </Form.Item>
                </Col>
              </Row>
            </Card>

            {/* Terms Information */}
            <Card type="inner" title="Terms & Conditions">
              <Row gutter={16}>
                <Col span={12}>
                  <Form.Item
                    label="Delivery Terms"
                    name="delivery_terms"
                  >
                    <Select placeholder="Select delivery terms">
                      <Option value="EX-Work">EX-Work</Option>
                      <Option value="FOB">FOB</Option>
                      <Option value="C&F">C&F</Option>
                    </Select>
                  </Form.Item>
                </Col>
                <Col span={12}>
                  <Form.Item
                    label="Payment Terms"
                    name="payment_terms"
                  >
                    <Select placeholder="Select payment terms">
                      <Option value="30 days">30 days</Option>
                      <Option value="60 days">60 days</Option>
                      <Option value="90 days">90 days</Option>
                    </Select>
                  </Form.Item>
                </Col>
              </Row>
            </Card>

            {/* Submit Button */}
            <div style={{ textAlign: 'center', marginTop: '20px' }}>
              <Button
                type="primary"
                htmlType="submit"
                loading={loading}
                size="large"
                icon={<SaveOutlined />}
                style={{ minWidth: '200px' }}
              >
                Save Form 01
              </Button>
            </div>
          </Space>
        </Form>
      </Card>
    </div>
  );
};

export default CreatingPackingListForm01;

