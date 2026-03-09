import React, { useState } from 'react';
import { Card, Form, Input, Button, Space, message, Select } from 'antd';
import { ArrowLeftOutlined, PlusOutlined } from '@ant-design/icons';
import ItemsTable from './ItemsTable';
import AddItemModal from './AddItemModal';
import ExportPFLDetailedForm from './ExportPFLDetailedForm';
import { createPackingList, createExportPFLPackingList } from '../services/api';

const { Option } = Select;

const { TextArea } = Input;

const PackingListFormEntry = ({ selectedType, selectedDepartment, selectedFormType, onBack, onReset, onSuccess }) => {
  const [form] = Form.useForm();
  const [items, setItems] = useState([]);
  const [isAddItemModalVisible, setIsAddItemModalVisible] = useState(false);
  const [currentItem, setCurrentItem] = useState({
    item_name: '',
    quantity: 1,
    description: '',
    unit: 'Pcs'
  });
  const [loading, setLoading] = useState(false);

  // If this is Export PFL, use the detailed form
  if (selectedType === 'Export' && selectedDepartment === 'PFL') {
    return (
      <ExportPFLDetailedForm
        selectedType={selectedType}
        selectedDepartment={selectedDepartment}
        selectedFormType={selectedFormType}
        onBack={onBack}
        onReset={onReset}
        onSuccess={onSuccess}
      />
    );
  }

  // Add item to list
  const handleAddItem = () => {
    if (!currentItem.item_name || !currentItem.quantity) {
      message.warning('Please enter item name and quantity');
      return;
    }

    setItems([...items, { ...currentItem, key: Date.now() }]);
    setCurrentItem({
      item_name: '',
      quantity: 1,
      description: '',
      unit: 'Pcs'
    });
    setIsAddItemModalVisible(false);
    message.success('Item added successfully');
  };

  // Remove item from list
  const handleRemoveItem = (key) => {
    setItems(items.filter(item => item.key !== key));
    message.info('Item removed');
  };

  // Submit packing list
  const handleSubmit = async (values) => {
    if (items.length === 0) {
      message.warning('Please add at least one item to the packing list');
      return;
    }

    setLoading(true);

    try {
      let response;
      
      // Check if this is Export PFL
      if (selectedType === 'Export' && selectedDepartment === 'PFL') {
        // For Export PFL, use the special API endpoint
        const exportPayload = {
          form_type: values.form_type || 'Master Data',
          customer_name: values.customer_name || '',
          reference_no: values.reference_no || '',
          remarks: values.remarks || null,
          created_by: 'system', // You can get this from user context
          items: items.map(({ key, ...item }) => item) // Remove key field
        };

        response = await createExportPFLPackingList(exportPayload);
        
        if (response.success) {
          message.success(`${values.form_type} packing list created and saved to PFLMaster.xlsx successfully!`);
        }
      } else {
        // For regular packing lists
        const payload = {
          type: selectedType,
          department: selectedDepartment,
          customer_name: values.customer_name || null,
          reference_no: values.reference_no || null,
          remarks: values.remarks || null,
          items: items.map(({ key, ...item }) => item) // Remove key field
        };

        response = await createPackingList(payload);
        
        if (response.success) {
          message.success('Packing list created successfully!');
        }
      }

      if (response.success) {
        form.resetFields();
        setItems([]);
        if (onSuccess) onSuccess();
        if (onReset) onReset();
      }
    } catch (error) {
      message.error('Failed to create packing list');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="report-full-container">
      <Card
        title={`Packing List - ${selectedType} - ${selectedDepartment}`}
        className="report-form-card"
        extra={
          <Space>
            <Button icon={<ArrowLeftOutlined />} onClick={onBack}>
              Back
            </Button>
            <Button onClick={onReset}>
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
              {selectedType === 'Export' && selectedDepartment === 'PFL' && (
                <Form.Item
                  label="Form Type"
                  name="form_type"
                  rules={[{ required: true, message: 'Please select form type' }]}
                >
                  <Select placeholder="Select form type">
                    <Option value="Master Data">01. Master Data</Option>
                    <Option value="Test 01">02. Test 01</Option>
                    <Option value="Test 03">03. Test 03</Option>
                  </Select>
                </Form.Item>
              )}
              <Form.Item
                label="Customer Name"
                name="customer_name"
                rules={[{ required: true, message: 'Please enter customer name' }]}
              >
                <Input placeholder="Enter customer name" />
              </Form.Item>
              <Form.Item
                label="Reference No"
                name="reference_no"
                rules={[{ required: true, message: 'Please enter reference number' }]}
              >
                <Input placeholder="Enter reference number" />
              </Form.Item>
            </Card>

            {/* Items Section */}
            <Card
              type="inner"
              title="Items"
              extra={
                <Button
                  type="primary"
                  icon={<PlusOutlined />}
                  onClick={() => setIsAddItemModalVisible(true)}
                >
                  Add Item
                </Button>
              }
            >
              <ItemsTable items={items} onRemoveItem={handleRemoveItem} />
            </Card>

            {/* Remarks */}
            <Card type="inner" title="Additional Information">
              <Form.Item
                label="Remarks"
                name="remarks"
              >
                <TextArea rows={4} placeholder="Enter any additional remarks" />
              </Form.Item>
            </Card>

            {/* Submit Button */}
            <Form.Item>
              <Button type="primary" htmlType="submit" block size="large" loading={loading}>
                Submit Packing List
              </Button>
            </Form.Item>
          </Space>
        </Form>
      </Card>

      {/* Add Item Modal */}
      <AddItemModal
        visible={isAddItemModalVisible}
        currentItem={currentItem}
        onItemChange={setCurrentItem}
        onAdd={handleAddItem}
        onCancel={() => {
          setIsAddItemModalVisible(false);
          setCurrentItem({
            item_name: '',
            quantity: 1,
            description: '',
            unit: 'Pcs'
          });
        }}
      />
    </div>
  );
};

export default PackingListFormEntry;
