import React, { useState, useEffect } from 'react';
import { Card, Form, Input, Button, Space, message, Select, InputNumber, Row, Col, Table, Popconfirm, Tag, Divider } from 'antd';
import { ArrowLeftOutlined, PlusOutlined, DeleteOutlined, ReloadOutlined, EyeOutlined, EditOutlined } from '@ant-design/icons';
import { createExportPFLPackingList, updateMasterData } from '../services/api';
import LabelReferenceSelect from '../../common/LabelReferenceSelect';
import {
  DEPARTMENTS,
  getDepartmentLabel,
  getInnerBoxConfig,
  getOuterSubBoxOptions,
  parseInnerBoxForEdit,
  HEATSEAL_ROLL_TYPE,
} from '../constants';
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
  const [filterDepartment, setFilterDepartment] = useState('');
  const [masterDataSearch, setMasterDataSearch] = useState('');
  const [editingMasterId, setEditingMasterId] = useState(null);

  const selectedDepartmentCode = Form.useWatch('department', form) || 'PFL';
  const innerBoxConfig = getInnerBoxConfig(selectedDepartmentCode);
  const innerBoxTypes = innerBoxConfig.types || [];
  const outerSubBoxOptions = getOuterSubBoxOptions(selectedDepartmentCode);

  const getInnerTypeOptions = (packingMethod) => {
    if (innerBoxConfig.twoStep && packingMethod) {
      return innerBoxConfig.typesByMethod?.[packingMethod] || [];
    }
    return innerBoxTypes;
  };

  const isHtRollRow = (item) =>
    innerBoxConfig.twoStep && item.packingMethod === 'Rolls';

  const isValidInnerRow = (item) => {
    if (!item.qty || item.qty <= 0) return false;
    if (innerBoxConfig.twoStep) {
      if (!item.packingMethod) return false;
      if (isHtRollRow(item)) return true;
      return Boolean(item.boxType);
    }
    return Boolean(item.boxType);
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
  }, []);

  useEffect(() => {
    fetchMasterData();
  }, [filterDepartment]);

  useEffect(() => {
    if (!innerBoxConfig.enabled) {
      setInnerBoxItems([]);
    }
    setOuterBoxItems((prev) =>
      prev.map((item) => ({ ...item, subBox: '' }))
    );
  }, [selectedDepartmentCode, innerBoxConfig.enabled]);

  const fetchMasterData = async () => {
    setMasterDataLoading(true);
    try {
      const apiBaseUrl = getApiBaseUrl();
      const params = {};
      if (filterDepartment) {
        params.department_code = filterDepartment;
      }
      const response = await axios.get(`${apiBaseUrl}/master-data/view`, { params });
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

  const filteredMasterDataList = masterDataList.filter((record) => {
    const query = masterDataSearch.trim().toLowerCase();
    if (!query) return true;

    const searchable = [
      record.customer_name,
      record.reference_no,
      record.department_name,
      record.department_code,
      getDepartmentLabel(record.department_code),
    ];

    return searchable.some((value) => value && String(value).toLowerCase().includes(query));
  });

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

  const hasValidOuterItems = () =>
    outerBoxItems.some((item) => item.boxType && item.qty > 0);

  const hasValidInnerItems = () =>
    innerBoxItems.some((item) => isValidInnerRow(item));

  const buildItemsPayload = () => {
    const items = [];

    if (innerBoxConfig.enabled) {
    innerBoxItems.forEach((item) => {
      if (!isValidInnerRow(item)) return;

      const rollRow = isHtRollRow(item);
      const boxType = rollRow ? HEATSEAL_ROLL_TYPE : item.boxType;
      const label = innerBoxConfig.twoStep
        ? rollRow
          ? 'Rolls'
          : `${item.packingMethod} (${boxType})`
        : innerBoxConfig.rollsOnly
          ? `Rolls (${boxType})`
          : boxType;

      const useRollsUnit =
        rollRow || innerBoxConfig.rollsOnly;

      items.push({
        item_name: `Inner Box - ${label}`,
        quantity: item.qty,
        unit: useRollsUnit ? 'Rolls' : 'Boxes',
        weight: 0,
        inner_box_size: boxType,
        inner_box_dimension: '',
        inner_packing_method: innerBoxConfig.twoStep ? item.packingMethod : (innerBoxConfig.rollsOnly ? 'Rolls' : ''),
          qty_per_inner_box: item.qty,
          max_qty_per_inner_box: item.qty,
          outer_box_type: '',
          outer_box_sub_type: '',
          outer_box_dimension: '',
          qty_per_outer_box: 0,
          max_qty_per_outer_box: 0
        });
    });
    }

    outerBoxItems.forEach((item) => {
      if (item.boxType && item.qty > 0) {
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

    return items;
  };

  const clearFormState = () => {
    form.resetFields();
    setInnerBoxItems([]);
    setOuterBoxItems([]);
    setEditingMasterId(null);
  };

  const handleEditMasterData = (record) => {
    const deptCode = record.department_code || 'PFL';
    const editConfig = getInnerBoxConfig(deptCode);

    setEditingMasterId(record.master_id);
    form.setFieldsValue({
      department: deptCode,
      customer_name: record.customer_name,
      customer_id: record.customer_id,
      reference_no: record.reference_no,
    });
    setInnerBoxItems(
      editConfig.enabled
        ? (record.inner_boxes || []).map((item, index) => {
            const parsed = parseInnerBoxForEdit(item, deptCode);
            return {
              key: item.item_id || `inner-${index}`,
              packingMethod: parsed.packingMethod,
              boxType: parsed.boxType,
              qty: item.quantity || 0,
            };
          })
        : []
    );
    setOuterBoxItems(
      (record.outer_boxes || []).map((item, index) => ({
        key: item.item_id || `outer-${index}`,
        boxType: item.box_type || '',
        dimension: item.dimension || '',
        subBox: item.sub_box || '',
        weight: item.weight || 0,
        qty: item.quantity || 0,
      }))
    );
    window.scrollTo({ top: 0, behavior: 'smooth' });
    message.info('Editing master data — update the form and click Save Changes');
  };

  const handleCancelEdit = () => {
    clearFormState();
    message.info('Edit cancelled');
  };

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

  const renderOuterSubBoxSelect = (value, record) => {
    if (!outerSubBoxOptions) return null;

    if (outerSubBoxOptions.grouped) {
      return (
        <Select
          value={value || undefined}
          onChange={(v) => updateOuterBoxItem(record.key, 'subBox', v)}
          placeholder="Select inner box type"
          style={{ width: '100%' }}
          allowClear
        >
          {outerSubBoxOptions.groups.map((group) => (
            <Select.OptGroup key={group.label} label={group.label}>
              {group.options.map((type) => (
                <Option key={`${group.label}-${type}`} value={type}>
                  {type}
                </Option>
              ))}
            </Select.OptGroup>
          ))}
        </Select>
      );
    }

    return (
      <Select
        value={value || undefined}
        onChange={(v) => updateOuterBoxItem(record.key, 'subBox', v)}
        placeholder="Select inner box type"
        style={{ width: '100%' }}
        allowClear
      >
        {outerSubBoxOptions.options.map((type) => (
          <Option key={type} value={type}>{type}</Option>
        ))}
      </Select>
    );
  };

  // Add inner box item
  const addInnerBoxItem = () => {
    const newItem = {
      key: Date.now(),
      packingMethod: innerBoxConfig.twoStep ? '' : undefined,
      boxType: '',
      qty: 0,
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
    setInnerBoxItems(innerBoxItems.map((item) => {
      if (item.key !== key) return item;
      const updated = { ...item, [field]: value };
      if (field === 'packingMethod') {
        updated.boxType = value === 'Rolls' ? HEATSEAL_ROLL_TYPE : '';
      }
      return updated;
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
    if (innerBoxConfig.enabled) {
      if (!hasValidInnerItems() && !hasValidOuterItems()) {
        message.error('Please add at least one inner box or outer box item');
        return;
      }
    } else if (!hasValidOuterItems()) {
      message.error('Please add at least one outer box item with quantity');
      return;
    }

    setLoading(true);
    try {
      const items = buildItemsPayload();

      const exportPayload = {
        form_type: 'Master Data',
        customer_id: values.customer_id || null,
        customer_name: values.customer_name || '',
        reference_no: values.reference_no || '',
        department: values.department,
        remarks: values.remarks || null,
        created_by: 'system',
        items: items
      };

      const response = editingMasterId
        ? await updateMasterData(editingMasterId, exportPayload)
        : await createExportPFLPackingList(exportPayload);

      if (response.success) {
        message.success(
          editingMasterId
            ? 'Master data updated successfully!'
            : 'Master Data packing list saved to database successfully!'
        );
        if (!editingMasterId) {
          setFormSubmitted(true);
        }
        clearFormState();
        fetchMasterData();
      } else {
        message.error(editingMasterId ? 'Failed to update master data' : 'Failed to save Master Data packing list');
      }
    } catch (error) {
      console.error('Error submitting form:', error);
      const action = editingMasterId ? 'update' : 'save';
      const detail = error.response?.data?.detail;
      const detailText = typeof detail === 'string' ? detail : Array.isArray(detail) ? detail.map((d) => d.msg).join(', ') : '';
      message.error(
        `Failed to ${action} master data` +
        (detailText ? `: ${detailText}` : error.message ? `: ${error.message}` : '')
      );
    } finally {
      setLoading(false);
    }
  };

  const handleReset = () => {
    setFormSubmitted(false);
    clearFormState();
  };

  const innerBoxColumns = [
    ...(innerBoxConfig.twoStep ? [{
      title: 'Packing Method',
      dataIndex: 'packingMethod',
      key: 'packingMethod',
      width: 160,
      render: (text, record) => (
        <Select
          value={text || undefined}
          onChange={(value) => updateInnerBoxItem(record.key, 'packingMethod', value)}
          placeholder="Box or Rolls"
          style={{ width: '100%' }}
        >
          {(innerBoxConfig.packingMethods || []).map((method) => (
            <Option key={method} value={method}>{method}</Option>
          ))}
        </Select>
      ),
    }] : []),
    {
      title: innerBoxConfig.twoStep ? 'Type / Size' : (innerBoxConfig.typeColumnTitle || 'Box Type'),
      dataIndex: 'boxType',
      key: 'boxType',
      render: (text, record) => {
        if (isHtRollRow(record)) {
          return <span>{HEATSEAL_ROLL_TYPE}</span>;
        }
        return (
          <Select
            value={text || undefined}
            onChange={(value) => updateInnerBoxItem(record.key, 'boxType', value)}
            placeholder={innerBoxConfig.twoStep && !record.packingMethod ? 'Select method first' : 'Select type'}
            disabled={innerBoxConfig.twoStep && !record.packingMethod}
            style={{ width: '100%' }}
          >
            {getInnerTypeOptions(record.packingMethod).map((type) => (
              <Option key={type} value={type}>{type}</Option>
            ))}
          </Select>
        );
      },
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
          placeholder={isHtRollRow(record) ? 'e.g. 500' : undefined}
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
    ...(innerBoxConfig.showOuterSubBox && outerSubBoxOptions ? [{
      title: innerBoxConfig.outerSubBoxTitle || 'Inner Box Type',
      dataIndex: 'subBox',
      key: 'subBox',
      width: 180,
      render: (text, record) => renderOuterSubBoxSelect(text, record),
    }] : []),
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
          title="Export Packing List - Master Data Saved"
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
              Your master data has been saved under the selected department
            </p>
          </div>
          </Card>
      </div>
    );
  }

  return (
    <div className="report-full-container">
      <Card
        title={editingMasterId ? `Edit Master Data #${editingMasterId}` : 'Packing List - Export - Master Data Entry'}
        className="report-form-card"
        extra={
          <Space>
            {editingMasterId && (
              <Button onClick={handleCancelEdit}>
                Cancel Edit
              </Button>
            )}
            <Button icon={<ArrowLeftOutlined />} onClick={onBack}>
              Back
            </Button>
            <Button onClick={handleReset}>
              Start Over
            </Button>
          </Space>
        }
      >
        {editingMasterId && (
          <div style={{
            marginBottom: 16,
            padding: '12px 16px',
            background: '#e6f4ff',
            border: '1px solid #91caff',
            borderRadius: 8,
          }}>
            Editing saved master data record. Make your changes and click <strong>Save Changes</strong>.
          </div>
        )}
        <Form
          form={form}
          layout="vertical"
          onFinish={handleSubmit}
        >
          <Space direction="vertical" size="middle" style={{ width: '100%' }}>
            {/* Reference Information */}
            <Card type="inner" title="01. Reference Information">
              <Row gutter={16}>
                <Col span={8}>
                  <Form.Item
                    label="Department"
                    name="department"
                    rules={[{ required: true, message: 'Please select department' }]}
                    initialValue="PFL"
                  >
                    <Select
                      placeholder="Select department"
                      onChange={() => setInnerBoxItems([])}
                    >
                      {DEPARTMENTS.map((dept) => (
                        <Option key={dept.code} value={dept.code}>
                          {dept.label} — {dept.displayName}
                        </Option>
                      ))}
                    </Select>
                  </Form.Item>
                </Col>
                <Col span={8}>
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
                <Col span={8}>
                  <Form.Item
                    label="Reference No"
                    name="reference_no"
                    rules={[{ required: true, message: 'Please select reference number' }]}
                  >
                    <LabelReferenceSelect />
                  </Form.Item>
                </Col>
              </Row>
            </Card>

            {innerBoxConfig.enabled ? (
              <Card
                type="inner"
                title={innerBoxConfig.sectionTitle}
                extra={
                  <Button type="primary" icon={<PlusOutlined />} onClick={addInnerBoxItem}>
                    {selectedDepartmentCode === 'HT'
                      ? 'Add Box / Rolls'
                      : selectedDepartmentCode === 'THERMAL'
                        ? 'Add Roll'
                        : 'Add Inner Box'}
                  </Button>
                }
              >
                <Table
                  columns={innerBoxColumns}
                  dataSource={innerBoxItems}
                  pagination={false}
                  size="small"
                  locale={{
                    emptyText: selectedDepartmentCode === 'HT'
                      ? 'Box: select method Box + type (Kandy/Small/Bodyline/Large). Rolls: select Rolls + enter labels per roll (e.g. 500).'
                      : selectedDepartmentCode === 'THERMAL'
                        ? 'Add roll types: Large Roll, Medium Rolls, or Small Rolls.'
                        : 'No inner box items added yet. Click "Add Inner Box" to start.',
                  }}
                />
              </Card>
            ) : (
              <Card type="inner" title="Inner Box Details">
                <div style={{
                  padding: '12px 16px',
                  background: '#f6ffed',
                  border: '1px solid #b7eb8f',
                  borderRadius: 8,
                  color: '#389e0d',
                }}>
                  Inner boxes are not used for {getDepartmentLabel(selectedDepartmentCode)}.
                  Enter outer box quantities only (qty-wise packing).
                </div>
              </Card>
            )}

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
                locale={{
                  emptyText: selectedDepartmentCode === 'HT'
                    ? 'Outer box: select type, Inner type = Roll, Qty = max 5000-packs per carton (e.g. 3).'
                    : 'No outer box items added yet. Click "Add Outer Box" to start.',
                }}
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
                {editingMasterId ? 'Save Changes' : 'Create Master Data'}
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
          <Space>
            <Select
              allowClear
              placeholder="Filter by department"
              style={{ width: 200 }}
              value={filterDepartment || undefined}
              onChange={(value) => setFilterDepartment(value || '')}
            >
              {DEPARTMENTS.map((dept) => (
                <Option key={dept.code} value={dept.code}>
                  {dept.label}
                </Option>
              ))}
            </Select>
            <Button
              icon={<ReloadOutlined />}
              onClick={fetchMasterData}
              loading={masterDataLoading}
            >
              Refresh
            </Button>
          </Space>
        }
      >
        <Input.Search
          allowClear
          placeholder="Search customer, reference no, or department..."
          value={masterDataSearch}
          onChange={(e) => setMasterDataSearch(e.target.value)}
          style={{ marginBottom: 16, maxWidth: 420 }}
        />
        <Table
          dataSource={filteredMasterDataList}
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
                          { title: 'Inner Box Type', dataIndex: 'sub_box', key: 'sub_box' },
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
              width: 180,
            },
            {
              title: 'Department',
              dataIndex: 'department_code',
              key: 'department_code',
              width: 120,
              render: (code, record) => (
                <Tag color="blue">
                  {record.department_name || getDepartmentLabel(code)}
                </Tag>
              ),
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
              width: 220,
              align: 'center',
              render: (_, record) => (
                <Space wrap>
                  <Button
                    type="link"
                    icon={<EditOutlined />}
                    onClick={() => handleEditMasterData(record)}
                  >
                    Edit
                  </Button>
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