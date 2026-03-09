import React from 'react';
import { useNavigate } from 'react-router-dom';
import { Input, Avatar, Dropdown, Menu, Button } from 'antd';
import { UserOutlined, LogoutOutlined, HomeOutlined } from '@ant-design/icons';
import '../../../styles/Dashboard.css';

const Navbar = ({ user, onLogout }) => {
  const navigate = useNavigate();

  const menu = (
    <Menu>
      <Menu.Item key="logout" icon={<LogoutOutlined />} onClick={onLogout}>
        Logout
      </Menu.Item>
    </Menu>
  );

  return (
    <div className="navbar">
      <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
        <Button 
          icon={<HomeOutlined />} 
          onClick={() => navigate('/')}
        >
          Back to Main
        </Button>
        <Input.Search
          placeholder="Search reports"
          style={{ maxWidth: 300 }}
          allowClear
        />
      </div>
      <Dropdown overlay={menu} trigger={['click']}>
        <div style={{ cursor: 'pointer', display: 'flex', alignItems: 'center', gap: 8 }}>
          <Avatar icon={<UserOutlined />} />
          <span>{user.username}</span>
        </div>
      </Dropdown>
    </div>
  );
};

export default Navbar;
