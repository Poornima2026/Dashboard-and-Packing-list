import React from 'react';
import { Table, Button } from 'antd';
import { DeleteOutlined } from '@ant-design/icons';

const ItemsTable = ({ items, onRemoveItem }) => {
  const columns = [
    {
      title: 'Item Name',
      dataIndex: 'item_name',
      key: 'item_name',
    },
    {
      title: 'Quantity',
      dataIndex: 'quantity',
      key: 'quantity',
    },
    {
      title: 'Unit',
      dataIndex: 'unit',
      key: 'unit',
    },
    {
      title: 'Description',
      dataIndex: 'description',
      key: 'description',
    },
    {
      title: 'Action',
      key: 'action',
      render: (_, record) => (
        <Button
          type="text"
          danger
          icon={<DeleteOutlined />}
          onClick={() => onRemoveItem(record.key)}
        >
          Remove
        </Button>
      ),
    },
  ];

  if (items.length === 0) {
    return (
      <p style={{ textAlign: 'center', color: '#999' }}>
        No items added yet. Click "Add Item" to start.
      </p>
    );
  }

  return (
    <Table
      columns={columns}
      dataSource={items}
      pagination={false}
      size="small"
    />
  );
};

export default ItemsTable;
