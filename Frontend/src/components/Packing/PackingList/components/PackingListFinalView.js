import React, { useState, useMemo, useEffect } from 'react';
import { useLocation } from 'react-router-dom';
import { Card, Input, Button, Table, message, Space, Select, Tag, Typography, Modal, Tooltip } from 'antd';
import { DownloadOutlined, SaveOutlined, ReloadOutlined, AppstoreAddOutlined, SyncOutlined } from '@ant-design/icons';
import {
  getFinalPackingListFull,
  saveFinalPackingList,
  previewFinalPackingWeights,
  downloadFinalPackingList,
  getFinalPackingListSummary,
  getFinalPackingListCartonDetails,
  getFinalPackingListShippingDetails,
  deleteFinalPackingList,
  allocateCTNNumbers,
  reallocateCTNNumbers,
  getApiErrorMessage,
} from '../services/api';
import '../../../../styles/Dashboard.css';

const { Option } = Select;
const { Title, Text } = Typography;
const LAST_FORM01_STORAGE_KEY = 'packing:lastForm01Id';

/** Rows with the same (PO, Reference) share one Item Type selection.
 *  A single PO can carry multiple references (e.g. HTR0000681 + MAN0000910),
 *  and each reference may need its own item type, so the group key combines both. */
const getPoGroupKey = (row) => {
  const po = row?.po_number;
  const ref = row?.product_code;
  const refKey = ref != null && String(ref).trim() !== '' ? String(ref).trim() : '';
  if (po != null && String(po).trim() !== '') {
    return `po:${String(po).trim()}|ref:${refKey}`;
  }
  return `wo:${row?.workorderno || ''}|ref:${refKey}`;
};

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

  const applyFullData = (targetFormId, data) => {
    const formattedRows = (data.rows || []).map((row, index) => ({
      key: `${targetFormId}-${row.ctn_number ?? 'na'}-${row.workorderno}-${index}`,
      ...row,
    }));

    setRows(formattedRows);
    setSizeColumns(data.size_columns || []);
    setItemOptions(data.item_options || []);
    setHasSavedData(data.has_saved_data || false);
    setSummaryData(data.summary || null);
    setCartonDetailsData(data.carton_details || null);
    setShippingDetailsData(data.shipping_details || null);
    setCtnStatus(data.ctn_status || null);

    if (data.ctn_status && !data.ctn_status.has_allocation) {
      if (data.ctn_status.total_items === 0 && (data.rows || []).length > 0) {
        message.warning(
          `Form ${targetFormId}: work orders are not saved in the database. Allocate CTN will sync them automatically, or go back and Confirm & Save.`,
          8
        );
      } else {
        message.warning(
          `Form ${targetFormId}: CTN not allocated yet. Click "Allocate CTN" before saving weights.`,
          6
        );
      }
    }
  };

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
      const response = await getFinalPackingListFull(targetFormId);
      if (response.success) {
        applyFullData(targetFormId, response.data || {});
      } else {
        message.error('Failed to load packing list');
      }
    } catch (error) {
      console.error(error);
      message.error(getApiErrorMessage(error, 'Failed to load packing list'));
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
        const hide = message.loading(
          'Allocating CTN numbers… large forms may take 5–10 minutes. Please wait.',
          0
        );
        try {
          const response = await allocateCTNNumbers(form01Id);
          if (response.success) {
            message.success(response.message || 'CTN allocation completed successfully');
            hide();
            const loadHide = message.loading('Loading packing list…', 0);
            try {
              await loadData(form01Id);
            } finally {
              loadHide();
            }
          } else {
            message.error('Failed to allocate CTN');
          }
        } catch (error) {
          console.error(error);
          message.error(getApiErrorMessage(error, 'Failed to allocate CTN'));
        } finally {
          hide();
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
        const hide = message.loading(
          'Re-allocating CTN numbers… large forms may take 5–10 minutes. Please wait.',
          0
        );
        try {
          const response = await reallocateCTNNumbers(form01Id);
          if (response.success) {
            message.success(response.message || 'CTN re-allocation completed successfully');
            hide();
            const loadHide = message.loading('Loading packing list…', 0);
            try {
              await loadData(form01Id);
            } finally {
              loadHide();
            }
          } else {
            message.error('Failed to re-allocate CTN');
          }
        } catch (error) {
          console.error(error);
          message.error(getApiErrorMessage(error, 'Failed to re-allocate CTN'));
        } finally {
          hide();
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

  const applyWeightsToPoGroup = (prevRows, poGroupKey, itemType, weightsByWorkorder) =>
    prevRows.map((row) => {
      if (getPoGroupKey(row) !== poGroupKey) return row;
      const woWeights = weightsByWorkorder?.[row.workorderno];
      const ctnWeights =
        woWeights?.[row.ctn_number] ?? woWeights?.[String(row.ctn_number)];
      return {
        ...row,
        item_type: itemType,
        gross_weight: ctnWeights?.gross_weight ?? null,
        net_weight: ctnWeights?.net_weight ?? null,
      };
    });

  const fetchWeightsForWorkorder = async (
    targetFormId,
    workorderno,
    itemType,
    productCode,
    woColor
  ) => {
    const response = await previewFinalPackingWeights(targetFormId, {
      workorderno,
      item_type: itemType,
      product_code: productCode,
      wo_color: woColor,
    });
    if (!response.success || !response.data?.success) {
      return {
        ok: false,
        message: response.message || response.data?.message,
      };
    }
    const { per_weight: perWeight, weights_by_ctn: weightsByCtn } = response.data;
    return { ok: true, perWeight, weightsByCtn };
  };

  const handleItemChange = async (value, record) => {
    const poGroupKey = getPoGroupKey(record);
    const poRows = rows.filter((row) => getPoGroupKey(row) === poGroupKey);
    const uniqueWorkorders = [
      ...new Set(poRows.map((row) => row.workorderno).filter(Boolean)),
    ];

    if (!value) {
      setRows((prevRows) =>
        prevRows.map((row) =>
          getPoGroupKey(row) === poGroupKey
            ? { ...row, item_type: null, gross_weight: null, net_weight: null }
            : row
        )
      );
      return;
    }

    if (!form01Id) {
      message.warning('Form 01 ID is required');
      return;
    }

    const applyItemTypeOnly = () => {
      setRows((prevRows) =>
        prevRows.map((row) =>
          getPoGroupKey(row) === poGroupKey ? { ...row, item_type: value } : row
        )
      );
    };

    if (ctnStatus && !ctnStatus.has_allocation) {
      applyItemTypeOnly();
      message.warning('Allocate CTN first, then weights can be calculated.');
      return;
    }

    try {
      const weightsByWorkorder = {};
      let perWeight = null;
      let weightFailed = false;
      let failMessage = '';

      for (const workorderno of uniqueWorkorders) {
        const sampleRow = poRows.find((row) => row.workorderno === workorderno);
        if (!sampleRow) continue;

        const result = await fetchWeightsForWorkorder(
          form01Id,
          workorderno,
          value,
          sampleRow.product_code,
          sampleRow.wo_color
        );

        if (!result.ok) {
          weightFailed = true;
          failMessage =
            result.message ||
            `No label weight found for "${sampleRow.product_code}" / "${value}"`;
          break;
        }

        weightsByWorkorder[workorderno] = result.weightsByCtn;
        perWeight = result.perWeight;
      }

      if (weightFailed) {
        message.warning(failMessage);
        applyItemTypeOnly();
        return;
      }

      setRows((prev) =>
        applyWeightsToPoGroup(prev, poGroupKey, value, weightsByWorkorder)
      );

      const poLabel = record.po_number ? `PO ${record.po_number}` : 'this PO';
      const refLabel = record.product_code ? ` / Ref ${record.product_code}` : '';
      message.success(
        `Item type applied to all ${poRows.length} row(s) for ${poLabel}${refLabel} (${perWeight}g per label)`
      );
      loadSummaryData(form01Id);
      loadCartonDetailsData(form01Id);
      loadShippingDetailsData(form01Id);
    } catch (error) {
      console.error(error);
      message.error(error.response?.data?.detail || 'Failed to calculate weights');
      applyItemTypeOnly();
    }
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

    if (ctnStatus && !ctnStatus.has_allocation) {
      message.warning('Please allocate CTN numbers first, then select Item Type and Save.');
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
      const detail = error.response?.data?.detail;
      const msg = typeof detail === 'string'
        ? detail
        : Array.isArray(detail)
          ? detail.map((d) => d.msg || JSON.stringify(d)).join('; ')
          : null;
      message.error(msg || 'Failed to save packing list');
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
          const ctnNumber = record.ctn_number;
          const firstRowIndex = rows.findIndex(r => r.ctn_number === ctnNumber);
          const isFirstRowOfCTN = index === firstRowIndex;

          if (isFirstRowOfCTN) {
            return (
              <span>{value != null && value !== '' ? Number(value).toFixed(2) : '-'}</span>
            );
          }
          return <span>-</span>;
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
        width: 280,
        ellipsis: false,
        onCell: () => ({ className: 'final-packing-ref-cell' }),
        render: (value) => {
          if (!value) return '-';
          return (
            <Tooltip title={value} placement="topLeft">
              <span className="final-packing-ref-text">{value}</span>
            </Tooltip>
          );
        },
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
              onChange={(val) => handleItemChange(val, record)}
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
                      title: 'Item',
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

