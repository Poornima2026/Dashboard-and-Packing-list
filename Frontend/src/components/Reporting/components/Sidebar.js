import React from 'react';
import { Menu } from 'antd';
import {
  FileTextOutlined,
  DatabaseOutlined,
  ContainerOutlined,
  SendOutlined,
  FileExcelOutlined,
  ClockCircleOutlined,
  CheckCircleOutlined,
  FileDoneOutlined,
} from '@ant-design/icons';
import '../../../styles/Dashboard.css'; // reuse same CSS for now

const Sidebar = ({ onSelect }) => {
  return (
    <div className="sidebar-container">
      <div className="sidebar-title">🧾 Dashboard</div>
      <Menu
        mode="inline"
        theme="dark"
        defaultSelectedKeys={['wastage']}
        onClick={({ key }) => onSelect(key)}
        className="sidebar-menu">
        <Menu.Item key="wastage" icon={<FileTextOutlined />}>
          Wastage Report
        </Menu.Item>
        <Menu.Item key="orderTracking" icon={<DatabaseOutlined />}>
          Order Tracking
        </Menu.Item>
       <Menu.Item key="outstanding" icon={<ContainerOutlined />}>
        Outstanding Report
        </Menu.Item>
        <Menu.Item key="summary" icon={<SendOutlined />}>
          Daily Plan Summary Report
        </Menu.Item>
         <Menu.Item key="callout" icon={<FileExcelOutlined  />}>
          Callout Report
        </Menu.Item>
        <Menu.Item key="csleadtime" icon={<FileExcelOutlined />}>
          CS Lead Time Report
        </Menu.Item>
        <Menu.Item key="ptodt" icon={<ClockCircleOutlined />}>
          Production to Dispatch Tracker
        </Menu.Item>
        <Menu.Item key="currentWorkOrder" icon={<CheckCircleOutlined />}>
          Current Work Order Status
        </Menu.Item>
        <Menu.Item key="dispatchReport" icon={<FileDoneOutlined />}>
          Daily Dispatch Report
        </Menu.Item>
        <Menu.Item key="fsc" icon={<FileExcelOutlined />}>
          FSC Report
        </Menu.Item>
      </Menu>
    </div>
  );
};
export default Sidebar;
