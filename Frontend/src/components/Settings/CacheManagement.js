import React, { useState, useEffect } from 'react';
import { Card, Button, Space, Typography, Divider, message, Modal, Statistic, Row, Col } from 'antd';
import { DeleteOutlined, ReloadOutlined, InfoCircleOutlined, ExclamationCircleOutlined } from '@ant-design/icons';
import {
  clearLocalStorage,
  clearSessionStorage,
  clearCacheKeepLogin,
  clearAllCacheAndReload,
  getCacheInfo
} from '../../utils/clearCache';

const { Title, Text, Paragraph } = Typography;
const { confirm } = Modal;

const CacheManagement = () => {
  const [cacheInfo, setCacheInfo] = useState(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    loadCacheInfo();
  }, []);

  const loadCacheInfo = () => {
    const info = getCacheInfo();
    setCacheInfo(info);
  };

  const handleClearLocalStorage = () => {
    confirm({
      title: 'Clear Local Storage?',
      icon: <ExclamationCircleOutlined />,
      content: 'This will clear all cached data including your login session. You will need to log in again.',
      okText: 'Clear',
      okType: 'danger',
      cancelText: 'Cancel',
      onOk() {
        setLoading(true);
        const success = clearLocalStorage();
        if (success) {
          message.success('Local storage cleared successfully');
          setTimeout(() => {
            window.location.href = '/login';
          }, 1000);
        } else {
          message.error('Failed to clear local storage');
          setLoading(false);
        }
      },
    });
  };

  const handleClearSessionStorage = () => {
    setLoading(true);
    const success = clearSessionStorage();
    if (success) {
      message.success('Session storage cleared successfully');
      loadCacheInfo();
    } else {
      message.error('Failed to clear session storage');
    }
    setLoading(false);
  };

  const handleClearCacheKeepLogin = () => {
    confirm({
      title: 'Clear Cache (Keep Login)?',
      icon: <InfoCircleOutlined />,
      content: 'This will clear all cached data but preserve your login session.',
      okText: 'Clear',
      okType: 'primary',
      cancelText: 'Cancel',
      onOk() {
        setLoading(true);
        const success = clearCacheKeepLogin();
        if (success) {
          message.success('Cache cleared successfully (login preserved)');
          loadCacheInfo();
        } else {
          message.error('Failed to clear cache');
        }
        setLoading(false);
      },
    });
  };

  const handleClearAllAndReload = () => {
    confirm({
      title: 'Clear All Cache and Reload?',
      icon: <ExclamationCircleOutlined />,
      content: 'This will clear ALL cache data and reload the page. You will need to log in again.',
      okText: 'Clear & Reload',
      okType: 'danger',
      cancelText: 'Cancel',
      onOk() {
        clearAllCacheAndReload();
      },
    });
  };

  return (
    <div style={{ padding: '24px' }}>
      <Card>
        <Title level={3}>🧹 Cache Management</Title>
        <Paragraph>
          Clear cached data to free up space and resolve potential issues. Use these tools carefully as clearing cache may log you out.
        </Paragraph>

        <Divider />

        {/* Cache Statistics */}
        <Card type="inner" title="Cache Statistics" style={{ marginBottom: 24 }}>
          {cacheInfo && (
            <Row gutter={16}>
              <Col span={8}>
                <Statistic title="Items Stored" value={cacheInfo.itemCount} />
              </Col>
              <Col span={8}>
                <Statistic title="Size (KB)" value={cacheInfo.sizeKB} />
              </Col>
              <Col span={8}>
                <Statistic title="Size (MB)" value={cacheInfo.sizeMB} precision={3} />
              </Col>
            </Row>
          )}
          <Button
            icon={<ReloadOutlined />}
            onClick={loadCacheInfo}
            style={{ marginTop: 16 }}
          >
            Refresh Stats
          </Button>
        </Card>

        {/* Cache Actions */}
        <Card type="inner" title="Cache Actions">
          <Space direction="vertical" size="large" style={{ width: '100%' }}>
            
            <div>
              <Title level={5}>Clear Cache (Keep Login)</Title>
              <Text type="secondary">Recommended: Clears cached data but preserves your login session</Text>
              <br />
              <Button
                type="primary"
                icon={<DeleteOutlined />}
                onClick={handleClearCacheKeepLogin}
                loading={loading}
                style={{ marginTop: 8 }}
              >
                Clear Cache (Keep Login)
              </Button>
            </div>

            <Divider />

            <div>
              <Title level={5}>Clear Session Storage</Title>
              <Text type="secondary">Clears temporary session data (safe, won't affect login)</Text>
              <br />
              <Button
                icon={<DeleteOutlined />}
                onClick={handleClearSessionStorage}
                loading={loading}
                style={{ marginTop: 8 }}
              >
                Clear Session Storage
              </Button>
            </div>

            <Divider />

            <div>
              <Title level={5}>Clear Local Storage</Title>
              <Text type="secondary" style={{ color: '#ff4d4f' }}>
                Warning: This will log you out! Use only if experiencing issues.
              </Text>
              <br />
              <Button
                danger
                icon={<DeleteOutlined />}
                onClick={handleClearLocalStorage}
                loading={loading}
                style={{ marginTop: 8 }}
              >
                Clear Local Storage (Logout)
              </Button>
            </div>

            <Divider />

            <div>
              <Title level={5}>Clear All & Reload</Title>
              <Text type="secondary" style={{ color: '#ff4d4f' }}>
                Nuclear option: Clears everything and reloads the page. Use as last resort.
              </Text>
              <br />
              <Button
                danger
                type="primary"
                icon={<ReloadOutlined />}
                onClick={handleClearAllAndReload}
                loading={loading}
                style={{ marginTop: 8 }}
              >
                Clear All & Reload
              </Button>
            </div>

          </Space>
        </Card>

        {/* Instructions */}
        <Card type="inner" title="Manual Cache Clearing" style={{ marginTop: 24 }}>
          <Space direction="vertical">
            <Text strong>Browser Cache:</Text>
            <Text>• Press <Text code>Ctrl + Shift + Delete</Text> to open browser cache settings</Text>
            <Text>• Or press <Text code>Ctrl + F5</Text> to hard reload the page</Text>

            <Divider />

            <Text strong>Backend Cache:</Text>
            <Text>• Run <Text code>python clear_cache.py</Text> in the Backend directory</Text>
            <Text>• Restart the backend server to clear memory cache</Text>

            <Divider />

            <Text strong>Complete Reset:</Text>
            <Text>1. Clear browser cache (Ctrl + Shift + Delete)</Text>
            <Text>2. Run backend cache cleaner</Text>
            <Text>3. Restart both backend and frontend servers</Text>
          </Space>
        </Card>
      </Card>
    </div>
  );
};

export default CacheManagement;

