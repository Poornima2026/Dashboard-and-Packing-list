import React, { useState, useMemo, useEffect } from 'react';
import { useLocation } from 'react-router-dom';
import { Card, Input, Button, Table, message, Space, Select, Tag, Typography, Modal } from 'antd';
import { DownloadOutlined, SaveOutlined, ReloadOutlined, AppstoreAddOutlined, SyncOutlined } from '@ant-design/icons';
import {
  getFinalPackingList,
  saveFinalPackingList,
  downloadFinalPackingList,
  getFinalPackingListSummary,
  getFinalPackingListCartonDetails,
  getFinalPackingListShippingDetails,
  deleteFinalPackingList,
  allocateCTNNumbers,
  reallocateCTNNumbers,
  getCTNAllocationStatus,
} from '../services/api';
import '../../../../styles/Dashboard.css';

const { Option } = Select;
const { Title, Text } = Typography;
const LAST_FORM01_STORAGE_KEY = 'packing:lastForm01Id';

const PackingListFinalView = () => {
  const location = useLocation();
  const [form01Id, setForm01Id] = useState('');
  const [pendingLoadId, setPendingLoadId] = useState(null);
  const [loading, setLoading] = useState(false);
  const [rows, setRows] = useState([]);
  const [sizeColumns, setSizeColumns] = useState([]);
  const [itemOptions, setItemOptions] = useState([]);
  const [hasSavedData, setHasSavedData] = useState(false);
  const [summaryData, setSummaryData] = useState(null);
  const [cartonDetailsData, setCartonDetailsData] = useState(null);
  const [shippingDetailsData, setShippingDetailsData] = useState(null);
  const [ctnStatus, setCtnStatus] = useState(null);
  const [allocatingCTN, setAllocatingCTN] = useState(false);
  // Removed redundant local ResizeObserver suppression (handled in index.js)

  const handleRegenerate = async () => {
    if (!form01Id) return;
    try {
      setLoading(true);
      await deleteFinalPackingList(form01Id);
      message.success('Data regenerated');
      await loadData(form01Id);
    } catch (error) {
      console.error(error);
      message.error('Failed to regenerate');
    } finally {
      setLoading(false);
    }
  };



  const loadData = async (overrideId) => {
    const targetFormId = overrideId ?? form01Id;
    if (!targetFormId) {
      message.warning('Please enter Form 01 ID');
      return;
    }

    setLoading(true);
    try {
      const response = await getFinalPackingList(targetFormId);
      if (response.success) {
        const data = response.data || {};

        const formattedRows = (data.rows || []).map((row, index) => ({
          key: `${row.header_id}-${row.workorderno}-${index}`,
          ...row,
        }));

        setRows(formattedRows);
        setSizeColumns(data.size_columns || []);
        setItemOptions(data.item_options || []);
        setHasSavedData(data.has_saved_data || false);

        // Load summary data, carton details, shipping details, and CTN status
        loadSummaryData(targetFormId);
        loadCartonDetailsData(targetFormId);
        loadShippingDetailsData(targetFormId);
        loadCTNStatus(targetFormId);
      } else {
        message.error('Failed to load packing list');
      }
    } catch (error) {
      console.error(error);
      message.error('Failed to load packing list');
    } finally {
      setLoading(false);
    }
  };

  const loadSummaryData = async (targetFormId) => {
    try {
      const response = await getFinalPackingListSummary(targetFormId);
      if (response.success) {
        setSummaryData(response.data);
      }
    } catch (error) {
      console.error('Error loading summary:', error);
      // Don't show error message, just log it
    }
  };

  const loadCartonDetailsData = async (targetFormId) => {
    try {
      const response = await getFinalPackingListCartonDetails(targetFormId);
      if (response.success) {
        setCartonDetailsData(response.data);
      }
    } catch (error) {
      console.error('Error loading carton details:', error);
      // Don't show error message, just log it
    }
  };

  const loadShippingDetailsData = async (targetFormId) => {
    try {
      const response = await getFinalPackingListShippingDetails(targetFormId);
      if (response.success) {
        setShippingDetailsData(response.data);
      }
    } catch (error) {
      console.error('Error loading shipping details:', error);
      // Don't show error message, just log it
    }
  };

  const loadCTNStatus = async (targetFormId) => {
    try {
      const response = await getCTNAllocationStatus(targetFormId);
      if (response.success) {
        setCtnStatus(response.data);
      }
    } catch (error) {
      console.error('Error loading CTN status:', error);
      // Don't show error message, just log it
    }
  };

  const handleAllocateCTN = async () => {
    if (!form01Id) {
      message.warning('Please load a Form 01 first');
      return;
    }

    Modal.confirm({
      title: 'Allocate CTN Numbers',
      content: 'This will allocate CTN numbers and outer box dimensions to all work orders. Continue?',
      okText: 'Yes, Allocate',
      cancelText: 'Cancel',
      onOk: async () => {
        setAllocatingCTN(true);
        try {
          const response = await allocateCTNNumbers(form01Id);
          if (response.success) {
            message.success(response.message || 'CTN allocation completed successfully');
            // Reload data to show updated CTN numbers
            await loadData(form01Id);
          } else {
            message.error('Failed to allocate CTN');
          }
        } catch (error) {
          console.error(error);
          message.error(error.response?.data?.detail || 'Failed to allocate CTN');
        } finally {
          setAllocatingCTN(false);
        }
      },
    });
  };

  const handleReallocateCTN = async () => {
    if (!form01Id) {
      message.warning('Please load a Form 01 first');
      return;
    }

    Modal.confirm({
      title: 'Re-allocate CTN Numbers',
      content: 'This will clear existing CTN allocations and re-allocate from scratch. Continue?',
      okText: 'Yes, Re-allocate',
      cancelText: 'Cancel',
      okType: 'danger',
      onOk: async () => {
        setAllocatingCTN(true);
        try {
          const response = await reallocateCTNNumbers(form01Id);
          if (response.success) {
            message.success(response.message || 'CTN re-allocation completed successfully');
            // Reload data to show updated CTN numbers
            await loadData(form01Id);
          } else {
            message.error('Failed to re-allocate CTN');
          }
        } catch (error) {
          console.error(error);
          message.error(error.response?.data?.detail || 'Failed to re-allocate CTN');
        } finally {
          setAllocatingCTN(false);
        }
      },
    });
  };

  useEffect(() => {
    if (typeof window === 'undefined') return;

    const params = new URLSearchParams(location.search);
    const paramId = params.get('form01');

    if (paramId) {
      setForm01Id(paramId);
      window.localStorage.setItem(LAST_FORM01_STORAGE_KEY, paramId);
      setPendingLoadId(paramId);
      return;
    }

    const storedId = window.localStorage.getItem(LAST_FORM01_STORAGE_KEY);
    if (storedId) {
      setForm01Id(storedId);
      setPendingLoadId(storedId);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [location.search]);

  useEffect(() => {
    if (pendingLoadId) {
      loadData(pendingLoadId);
      setPendingLoadId(null);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [pendingLoadId]);

  const handleGrossWeightChange = (value, ctnNumber) => {
    setRows((prevRows) => {
      const grossWeight = value ? parseFloat(value) : null;

      // Update all rows with the same CTN number
      return prevRows.map((row) => {
        if (row.ctn_number === ctnNumber) {
          const outerWeight = row.outer_box_weight || 0;
          return {
            ...row,
            gross_weight: grossWeight,
            net_weight: grossWeight !== null ? parseFloat((grossWeight - outerWeight).toFixed(2)) : null,
          };
        }
        return row;
      });
    });
  };

  const handleItemChange = (value, poNumber) => {
    setRows((prevRows) =>
      prevRows.map((row) =>
        row.po_number === poNumber
          ? {
            ...row,
            item_type: value,
          }
          : row
      )
    );
  };

  const handleSave = async () => {
    if (!form01Id) {
      message.warning('Please enter Form 01 ID');
      return;
    }

    if (!rows.length) {
      message.warning('No rows to save');
      return;
    }

    setLoading(true);
    try {
      const payloadRows = rows.map((row) => ({
        form01_id: form01Id,
        header_id: row.header_id,
        workorderno: row.workorderno,
        main_workorder_no: row.main_workorder_no,  // Added for CTN grouping
        ctn_number: row.ctn_number,
        dimension_l: row.dimension_l,
        dimension_w: row.dimension_w,
        dimension_h: row.dimension_h,
        outer_box_type: row.outer_box_type,  // Added outer_box_type
        net_weight: row.net_weight,
        gross_weight: row.gross_weight,
        po_number: row.po_number,
        salesorderno: row.salesorderno,  // Added salesorderno
        product_code: row.product_code,
        wo_color: row.wo_color,
        item_type: row.item_type,
        outer_box_weight: row.outer_box_weight,
        size_data: row.size_data,
      }));
      const response = await saveFinalPackingList(form01Id, payloadRows);
      if (response.success) {
        message.success(response.message || 'Packing list saved successfully');
        setHasSavedData(true);
        // Reload data to show calculated gross/net weight from backend
        await loadData(form01Id);
      } else {
        message.error('Failed to save packing list');
      }
    } catch (error) {
      console.error(error);
      message.error('Failed to save packing list');
    } finally {
      setLoading(false);
    }
  };

  const handleDownload = async () => {
    if (!form01Id) {
      message.warning('Please enter Form 01 ID');
      return;
    }
    try {
      const blob = await downloadFinalPackingList(form01Id);
      const url = window.URL.createObjectURL(new Blob([blob]));
      const link = document.createElement('a');
      link.href = url;
      link.setAttribute('download', `Packing_List_Form01_${form01Id}.xlsx`);
      document.body.appendChild(link);
      link.click();
      link.remove();
      message.success('Download started');
    } catch (error) {
      console.error(error);
      message.error('Failed to download Excel');
    }
  };

  const columns = useMemo(() => {
    // Helper function to calculate rowSpan for CTN-based columns
    const getCTNRowSpan = (record, index) => {
      const ctnNumber = record.ctn_number;

      // Find all rows with the same CTN number
      const sameCtns = rows.filter(r => r.ctn_number === ctnNumber);
      const firstIndex = rows.findIndex(r => r.ctn_number === ctnNumber);

      // If this is the first row of this CTN, return the count
      if (index === firstIndex) {
        return sameCtns.length;
      }

      // Otherwise, return 0 to hide the cell
      return 0;
    };

    const baseColumns = [
      {
        title: 'CTN',
        dataIndex: 'ctn_display',
        key: 'ctn_display',
        width: 70,
        ellipsis: true,
        align: 'center',
        onCell: (record, index) => {
          const rowSpan = getCTNRowSpan(record, index);
          return { rowSpan };
        },
      },
      {
        title: 'Workorder No',
        dataIndex: 'workorderno',
        key: 'workorderno',
        width: 150,
        ellipsis: true,
        render: (value) => <Text strong style={{ whiteSpace: 'nowrap' }}>{value}</Text>,
      },
      {
        title: 'Dimensions (cm)',
        children: [
          {
            title: 'H',
            dataIndex: 'dimension_h',
            key: 'dimension_h',
            width: 80,
            align: 'center',
            render: (value) => (value ?? '-'),
          },
          {
            title: 'W',
            dataIndex: 'dimension_w',
            key: 'dimension_w',
            width: 80,
            align: 'center',
            render: (value) => (value ?? '-'),
          },
          {
            title: 'L',
            dataIndex: 'dimension_l',
            key: 'dimension_l',
            width: 80,
            align: 'center',
            render: (value) => {
              // Ensure we display the value properly, even if it's 0
              if (value === null || value === undefined || value === '') {
                return '-';
              }
              return String(value);
            },
          },
        ],
      },
      {
        title: 'Gross Weight (Kg)',
        dataIndex: 'gross_weight',
        key: 'gross_weight',
        width: 100,
        ellipsis: false,
        render: (value, record, index) => {
          // Find if this is the first row for this CTN number
          const ctnNumber = record.ctn_number;
          const firstRowIndex = rows.findIndex(r => r.ctn_number === ctnNumber);
          const isFirstRowOfCTN = index === firstRowIndex;

          // Only show input for the first row of each CTN
          if (isFirstRowOfCTN) {
            return (
              <Input
                type="number"
                min="0"
                step="0.01"
                value={value ?? ''}
                onChange={(e) => handleGrossWeightChange(e.target.value, ctnNumber)}
                style={{ width: '100%' }}
                placeholder="Wgt"
              />
            );
          } else {
            // For other rows in the same CTN, just display the value
            return <span>{value ?? '-'}</span>;
          }
        },
        onCell: (record, index) => {
          const rowSpan = getCTNRowSpan(record, index);
          return { rowSpan };
        },
      },
      {
        title: 'Net Weight (Kg)',
        dataIndex: 'net_weight',
        key: 'net_weight',
        width: 100,
        align: 'right',
        ellipsis: false,
        render: (value) => value ?? '-',
        onCell: (record, index) => {
          const rowSpan = getCTNRowSpan(record, index);
          return { rowSpan };
        },
      },
      {
        title: 'PO Number',
        dataIndex: 'po_number',
        key: 'po_number',
        width: 110,
        ellipsis: true,
        render: (value) => <span style={{ whiteSpace: 'nowrap' }}>{value || '-'}</span>,
      },
      {
        title: 'Sales Order',
        dataIndex: 'salesorderno',
        key: 'salesorderno',
        width: 120,
        ellipsis: true,
        render: (value) => <span style={{ whiteSpace: 'nowrap' }}>{value || '-'}</span>,
      },
      {
        title: 'Ref',
        dataIndex: 'product_code',
        key: 'product_code',
        width: 110,
        ellipsis: true,
        render: (value) => <span style={{ whiteSpace: 'nowrap' }}>{value || '-'}</span>,
      },
      {
        title: 'Color',
        dataIndex: 'wo_color',
        key: 'wo_color',
        width: 90,
        ellipsis: true,
        align: 'center',
        render: (value) => (value ? <Tag color="blue" style={{ fontSize: '10px', margin: 0 }}>{value}</Tag> : '-'),
      },
      {
        title: 'Item Type',
        dataIndex: 'item_type',
        key: 'item_type',
        width: 200,
        ellipsis: false,
        render: (value, record) => {
          // Include current value in options if not already present (e.g. from previous save)
          const options = value && !itemOptions.includes(value)
            ? [value, ...itemOptions]
            : itemOptions;
          return (
            <Select
              allowClear
              placeholder="Select item type"
              value={value || undefined}
              style={{ width: '100%' }}
              onChange={(val) => handleItemChange(val, record.po_number)}
            >
              {options.map((option) => (
                <Option key={option} value={option}>
                  {option}
                </Option>
              ))}
            </Select>
          );
        },
      },
    ];

    // Create dynamic size columns - ensure all sizes from backend are displayed
    const dynamicSizeColumns = sizeColumns.map((size) => {
      // Clean size name (remove trailing slashes, trim) - this matches backend cleaned sizes
      const cleanSize = String(size).trim().replace(/\/+$/, '');

      return {
        title: cleanSize || size, // Display name without slash
        dataIndex: cleanSize, // Use cleaned size as dataIndex to match backend data keys
        key: `size_${cleanSize}`, // Unique key
        width: 100,
        align: 'right',
        ellipsis: false,
        render: (value, record) => {
          // Try multiple ways to get the value
          let displayValue = value;

          // If value is null/undefined, try cleaned key first (most likely match)
          if (displayValue === null || displayValue === undefined || displayValue === '') {
            displayValue = record[cleanSize];
          }

          // If still not found, try original size (with trailing slash)
          if (displayValue === null || displayValue === undefined || displayValue === '') {
            displayValue = record[size];
          }

          // If still not found, try from size_data dictionary
          if (displayValue === null || displayValue === undefined || displayValue === '') {
            const sizeData = record.size_data || {};
            displayValue = sizeData[cleanSize] || sizeData[size] || 0;
          }

          // Convert to number and display
          if (displayValue === null || displayValue === undefined || displayValue === '') {
            return 0;
          }
          const numValue = Number(displayValue);
          return isNaN(numValue) ? 0 : numValue;
        },
      };
    });

    return [
      ...baseColumns,
      ...dynamicSizeColumns,
      {
        title: 'Grand Total',
        dataIndex: 'grand_total',
        key: 'grand_total',
        width: 140,
        align: 'right',
        ellipsis: false,
        render: (value, record) => {
          // Recalculate grand total from size columns to ensure accuracy
          let calculatedTotal = 0;
          if (sizeColumns && sizeColumns.length > 0) {
            sizeColumns.forEach(size => {
              const sizeValue = record[size] || record[`${size}/`] || 0;
              calculatedTotal += Number(sizeValue) || 0;
            });
          }

          // Use calculated total if available, otherwise use provided value
          const displayValue = calculatedTotal > 0 ? calculatedTotal : (value || 0);
          return <Text strong style={{ whiteSpace: 'nowrap' }}>{displayValue}</Text>;
        },
      },
    ];
  }, [sizeColumns, itemOptions]); // Removed 'rows' dependency to prevent unnecessary recalculations

  const processedRows = useMemo(() => {
    // Always show CTN number for all rows
    // Each work order may have its own CTN number
    return rows.map((row) => {
      return {
        ...row,
        ctn_display: row.ctn_number || row.ctn_display,
      };
    });
  }, [rows]);

  return (
    <div className="report-full-container">
      <Card
        title="Form 01 - Final Packing List"
        extra={
          <Space>
            <Input
              placeholder="Enter Form01 ID"
              value={form01Id}
              onChange={(e) => setForm01Id(e.target.value)}
              style={{ width: 180 }}
            />
            <Button
              type="primary"
              icon={<ReloadOutlined />}
              onClick={() => loadData()}
              loading={loading}
              style={{ marginRight: 8 }}
            >
              Load
            </Button>
            {hasSavedData && (
              <Button
                danger
                onClick={handleRegenerate}
                loading={loading}
                style={{ marginRight: 8 }}
              >
                Regenerate
              </Button>
            )}

            {/* CTN Allocation Buttons */}
            {rows.length > 0 && !ctnStatus?.has_allocation && (
              <Button
                type="primary"
                icon={<AppstoreAddOutlined />}
                onClick={handleAllocateCTN}
                loading={allocatingCTN}
                style={{ marginRight: 8, backgroundColor: '#52c41a', borderColor: '#52c41a' }}
              >
                Allocate CTN
              </Button>
            )}
            {rows.length > 0 && ctnStatus?.has_allocation && (
              <Button
                icon={<SyncOutlined />}
                onClick={handleReallocateCTN}
                loading={allocatingCTN}
                style={{ marginRight: 8 }}
              >
                Re-allocate CTN
              </Button>
            )}

            <Button
              icon={<SaveOutlined />}
              type="default"
              onClick={handleSave}
              disabled={!rows.length}
              loading={loading}
            >
              Save
            </Button>
            <Button
              icon={<DownloadOutlined />}
              type="primary"
              onClick={handleDownload}
              disabled={!rows.length}
            >
              Download Excel
            </Button>
          </Space>
        }
      >
        {/* Status Tags */}
        <div style={{ marginBottom: 16 }}>
          <Space>
            {hasSavedData && <Tag color="green">Using saved data</Tag>}
            {ctnStatus && rows.length > 0 && (
              <>
                {ctnStatus.has_allocation ? (
                  <Tag color="success" icon={<AppstoreAddOutlined />}>
                    CTN Allocated ({ctnStatus.total_ctns} cartons)
                  </Tag>
                ) : (
                  <Tag color="warning" icon={<AppstoreAddOutlined />}>
                    CTN Not Allocated
                  </Tag>
                )}
              </>
            )}
          </Space>
        </div>

        <Table
          dataSource={processedRows}
          columns={columns}
          loading={loading}
          pagination={false}
          scroll={{ x: 2500, y: 600 }}
          rowKey={(record) => record.key || `${record.header_id}-${record.workorderno}`}
          size="small"
          bordered={false}
          style={{
            whiteSpace: 'nowrap',
          }}
          className="final-packing-list-table"
        />

        {/* Summary and Calculations Card */}
        {rows.length > 0 && summaryData && (
          <Card
            type="inner"
            title="Summary & Calculations"
            style={{ marginTop: 16 }}
          >
            <Space direction="vertical" style={{ width: '100%' }} size="large">
              {/* Summary Table */}
              <div>
                <Title level={5}>Summary</Title>
                <Table
                  dataSource={summaryData.summary.map((item, index) => ({
                    key: index,
                    ...item,
                  }))}
                  columns={[
                    {
                      title: 'REFERENCE',
                      dataIndex: 'reference',
                      key: 'reference',
                      fixed: 'left',
                      width: 200,
                      render: (text) => <Text strong={text === 'TOTAL'}>{text}</Text>
                    },
                    {
                      title: 'CTN',
                      dataIndex: 'ctn',
                      key: 'ctn',
                      width: 100,
                      align: 'center',
                      render: (text, record) => <Text strong={record.reference === 'TOTAL'}>{text}</Text>
                    },
                    {
                      title: 'GW',
                      dataIndex: 'gw',
                      key: 'gw',
                      width: 150,
                      align: 'right',
                      render: (text, record) => <Text strong={record.reference === 'TOTAL'}>{text}</Text>
                    },
                    {
                      title: 'NW',
                      dataIndex: 'nw',
                      key: 'nw',
                      width: 150,
                      align: 'right',
                      render: (text, record) => <Text strong={record.reference === 'TOTAL'}>{text}</Text>
                    },
                    {
                      title: 'TOTAL',
                      dataIndex: 'total',
                      key: 'total',
                      width: 150,
                      align: 'right',
                      fixed: 'right',
                      render: (text, record) => <Text strong={record.reference === 'TOTAL'}>{text?.toLocaleString()}</Text>
                    },
                  ]}
                  pagination={false}
                  size="small"
                  bordered
                  scroll={{ x: 'max-content' }}
                  rowClassName={(record) => record.reference === 'TOTAL' ? 'summary-total-row' : ''}
                />
              </div>

              {/* Number of Carton Table */}
              <div>
                <Title level={5}>Number of Carton</Title>
                <Table
                  dataSource={
                    cartonDetailsData?.carton_details
                      ? [
                        ...cartonDetailsData.carton_details.map((item, index) => ({
                          key: `carton-${index}`,
                          count: item.number_of_carton,
                          gw_kgs: item.gw_kgs,
                          nw_kgs: item.nw_kgs,
                          dim_h: item.dimension_h,
                          dim_w: item.dimension_w,
                          dim_l: item.dimension_l,
                          volume_cbm: item.volume_cbm,
                        })),
                        // Add TOTAL row
                        {
                          key: 'total',
                          count: cartonDetailsData.total.number_of_carton,
                          gw_kgs: cartonDetailsData.total.gw_kgs,
                          nw_kgs: cartonDetailsData.total.nw_kgs,
                          dim_h: '',
                          dim_w: '',
                          dim_l: '',
                          volume_cbm: cartonDetailsData.total.volume_cbm,
                          isTotal: true,
                        },
                      ]
                      : []
                  }
                  columns={[
                    {
                      title: 'Number of carton',
                      dataIndex: 'count',
                      key: 'count',
                      render: (value, record) =>
                        record.isTotal ? <Text strong>TOTAL</Text> : value,
                    },
                    {
                      title: 'G.W. KGS',
                      dataIndex: 'gw_kgs',
                      key: 'gw_kgs',
                      render: (value, record) =>
                        record.isTotal ? <Text strong>{value}</Text> : value,
                    },
                    {
                      title: 'N.W KGS',
                      dataIndex: 'nw_kgs',
                      key: 'nw_kgs',
                      render: (value, record) =>
                        record.isTotal ? <Text strong>{value}</Text> : value,
                    },
                    {
                      title: 'DIMENSION',
                      children: [
                        { title: 'CM (H)', dataIndex: 'dim_h', key: 'dim_h', width: 80 },
                        { title: 'CM (W)', dataIndex: 'dim_w', key: 'dim_w', width: 80 },
                        { title: 'CM (L)', dataIndex: 'dim_l', key: 'dim_l', width: 80 },
                      ],
                    },
                    {
                      title: 'Volume CBM',
                      dataIndex: 'volume_cbm',
                      key: 'volume_cbm',
                      render: (value, record) =>
                        record.isTotal ? <Text strong>{value}</Text> : value,
                    },
                  ]}
                  pagination={false}
                  size="small"
                  bordered
                  rowClassName={(record) => (record.isTotal ? 'summary-total-row' : '')}
                />
              </div>

              {/* Additional Details */}
              <div>
                <Title level={5}>Shipping Details</Title>
                <Space direction="vertical" style={{ width: '100%' }}>
                  <Text>
                    <strong>CBM:</strong>{' '}
                    {shippingDetailsData?.cbm || 0}
                  </Text>
                  <Text>
                    <strong>NO.CTN:</strong>{' '}
                    {shippingDetailsData?.no_ctn || 0}
                  </Text>
                  <Text>
                    <strong>SHIPPING MODE:</strong>{' '}
                    {shippingDetailsData?.shipping_mode || 'N/A'}
                  </Text>
                  <Text>
                    <strong>FLIGHT DATE:</strong>{' '}
                    {shippingDetailsData?.flight_date || 'N/A'}
                  </Text>
                  <Text>
                    <strong>FLIGHT NAME:</strong>{' '}
                    {shippingDetailsData?.flight_name || 'N/A'}
                  </Text>
                  <Text>
                    <strong>DELIVERY TERMS:</strong>{' '}
                    {shippingDetailsData?.delivery_terms || 'N/A'}
                  </Text>
                  <Text>
                    <strong>PAYMENT TERMS:</strong>{' '}
                    {shippingDetailsData?.payment_terms || 'N/A'}
                  </Text>
                </Space>
              </div>
            </Space>
          </Card>
        )}
      </Card>
    </div>
  );
};

export default PackingListFinalView;

