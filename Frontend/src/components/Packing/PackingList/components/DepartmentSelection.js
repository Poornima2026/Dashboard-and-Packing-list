import React from 'react';
import { Card, Button, Space } from 'antd';
import { ArrowLeftOutlined } from '@ant-design/icons';
import { DEPARTMENTS } from '../constants';

const DepartmentSelection = ({ selectedType, onSelect, onBack }) => {
  return (
    <div className="report-full-container">
      <Card
        title={`Packing List - Select Department (${selectedType})`}
        className="report-form-card"
        extra={
          <Button icon={<ArrowLeftOutlined />} onClick={onBack}>
            Back
          </Button>
        }
      >
        <Space direction="vertical" size="large" style={{ width: '100%', textAlign: 'center' }}>
          <h3>Please select the department:</h3>
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: '16px', justifyContent: 'center' }}>
            {DEPARTMENTS.map((dept) => (
              <Button
                key={dept.key}
                type="primary"
                size="large"
                icon={<dept.icon />}
                onClick={() => onSelect(dept.key)}
                style={{ width: 180, height: 80, fontSize: '16px' }}
              >
                {dept.label}
              </Button>
            ))}
          </div>
        </Space>
      </Card>
    </div>
  );
};

export default DepartmentSelection;
