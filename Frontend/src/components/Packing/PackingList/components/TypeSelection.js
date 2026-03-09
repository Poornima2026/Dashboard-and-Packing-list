import React from 'react';
import { Card, Button, Space } from 'antd';
import { ExportOutlined, HomeOutlined } from '@ant-design/icons';
import { TYPES } from '../constants';

const TypeSelection = ({ onSelect }) => {
  return (
    <div className="report-full-container">
      <Card title="Packing List - Select Type" className="report-form-card">
        <Space direction="vertical" size="large" style={{ width: '100%', textAlign: 'center' }}>
          <h3>Please select the type of packing list:</h3>
          <Space size="large" style={{ justifyContent: 'center', width: '100%' }}>
            <Button
              type="primary"
              size="large"
              icon={<ExportOutlined />}
              onClick={() => onSelect(TYPES.EXPORT)}
              style={{ width: 200, height: 100, fontSize: '18px' }}
            >
              Export
            </Button>
            <Button
              type="primary"
              size="large"
              icon={<HomeOutlined />}
              onClick={() => onSelect(TYPES.LOCAL)}
              style={{ width: 200, height: 100, fontSize: '18px' }}
            >
              Local
            </Button>
          </Space>
        </Space>
      </Card>
    </div>
  );
};

export default TypeSelection;
