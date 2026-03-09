import React from 'react';
import { Modal, Input, InputNumber, Space } from 'antd';

const { TextArea } = Input;

const AddItemModal = ({ visible, currentItem, onItemChange, onAdd, onCancel }) => {
  return (
    <Modal
      title="Add Item"
      visible={visible}
      onOk={onAdd}
      onCancel={onCancel}
      okText="Add"
    >
      <Space direction="vertical" style={{ width: '100%' }}>
        <div>
          <label>Item Name *</label>
          <Input
            value={currentItem.item_name}
            onChange={(e) => onItemChange({ ...currentItem, item_name: e.target.value })}
            placeholder="Enter item name"
          />
        </div>
        <div>
          <label>Quantity *</label>
          <InputNumber
            value={currentItem.quantity}
            onChange={(value) => onItemChange({ ...currentItem, quantity: value })}
            min={1}
            style={{ width: '100%' }}
          />
        </div>
        <div>
          <label>Unit</label>
          <Input
            value={currentItem.unit}
            onChange={(e) => onItemChange({ ...currentItem, unit: e.target.value })}
            placeholder="e.g., Pcs, Kg, Box"
          />
        </div>
        <div>
          <label>Description</label>
          <TextArea
            value={currentItem.description}
            onChange={(e) => onItemChange({ ...currentItem, description: e.target.value })}
            rows={3}
            placeholder="Enter item description"
          />
        </div>
      </Space>
    </Modal>
  );
};

export default AddItemModal;
