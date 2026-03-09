import React, { useState } from 'react';
import { Tabs } from 'antd';
import CustomersManagement from './CustomersManagement';
import LabelWeightMaster from './LabelWeightMaster';

const { TabPane } = Tabs;

const SettingsPage = () => {
  const [activeTab, setActiveTab] = useState('customers');

  return (
    <div style={{ padding: '20px' }}>
      <Tabs activeKey={activeTab} onChange={setActiveTab}>
        <TabPane tab="👥 Customers" key="customers">
          <CustomersManagement />
        </TabPane>
        <TabPane tab="🏷️ Label Weight Master" key="label-weight-master">
          <LabelWeightMaster />
        </TabPane>
      </Tabs>
    </div>
  );
};

export default SettingsPage;

