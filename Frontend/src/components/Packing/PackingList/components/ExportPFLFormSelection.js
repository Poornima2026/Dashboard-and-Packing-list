import React, { useState, useEffect } from 'react';
import { Card, Button, Space, Select, message } from 'antd';
import { ArrowLeftOutlined, DatabaseOutlined, FormOutlined } from '@ant-design/icons';
import { getFormTypes, getMasterData } from '../services/api';

const { Option } = Select;

const ExportPFLFormSelection = ({ onSelect, onBack }) => {
  const [formTypes, setFormTypes] = useState([]);
  const [masterData, setMasterData] = useState([]);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    loadFormTypes();
    loadMasterData();
  }, []);

  const loadFormTypes = async () => {
    try {
      const response = await getFormTypes();
      if (response.success) {
        setFormTypes(response.data);
      } else {
        // Fallback to default form types
        setFormTypes(['Master Data']);
      }
    } catch (error) {
      console.error('Error loading form types:', error);
      // Fallback to default form types
      setFormTypes(['Master Data']);
    }
  };

  const loadMasterData = async () => {
    try {
      const response = await getMasterData();
      if (response.success) {
        setMasterData(response.data);
      }
    } catch (error) {
      console.error('Error loading master data:', error);
    }
  };

  const handleFormSelect = (formType) => {
    onSelect(formType);
  };

  const getFormIcon = (formType) => {
    switch (formType) {
      case 'Master Data':
        return <DatabaseOutlined />;
      case 'Creating Packing List':
        return <FormOutlined />;
      default:
        return <DatabaseOutlined />;
    }
  };

  return (
    <div className="report-full-container">
      <Card
        title="Export PFL - Select Form Type"
        className="report-form-card"
        extra={
          <Button icon={<ArrowLeftOutlined />} onClick={onBack}>
            Back
          </Button>
        }
      >
        <Space direction="vertical" size="large" style={{ width: '100%', textAlign: 'center' }}>
          
          {/* Form Type Cards */}
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: '16px', justifyContent: 'center' }}>
            {['Master Data', 'Creating Packing List'].map((formType) => (
              <Card
                key={formType}
                hoverable
                style={{
                  width: 280,
                  minHeight: 200,
                  cursor: 'pointer',
                  border: '2px solid #e5e7eb'
                }}
                onClick={() => handleFormSelect(formType)}
                bodyStyle={{ padding: '20px', textAlign: 'center' }}
              >
                <div style={{ fontSize: '48px', marginBottom: '16px', color: '#3b82f6' }}>
                  {getFormIcon(formType)}
                </div>
                <h4 style={{ margin: '0 0 12px 0', fontSize: '18px' }}>
                  {formType}
                </h4>
              </Card>
            ))}
          </div>
        </Space>
      </Card>
    </div>
  );
};

export default ExportPFLFormSelection;
