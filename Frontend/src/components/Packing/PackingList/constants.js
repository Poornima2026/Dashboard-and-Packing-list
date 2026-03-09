import {
  ExperimentOutlined,
  FireOutlined,
  BarcodeOutlined,
  PrinterOutlined,
} from '@ant-design/icons';

// Department configurations
export const DEPARTMENTS = [
  { key: 'PFL', label: '01. PFL', icon: ExperimentOutlined },
  { key: 'HT', label: '02. HT', icon: FireOutlined },
  { key: 'Thermal', label: '03. Thermal', icon: FireOutlined },
  { key: 'RFID', label: '04. RFID', icon: BarcodeOutlined },
  { key: 'Offset', label: '05. Offset', icon: PrinterOutlined },
];

// Type options
export const TYPES = {
  EXPORT: 'Export',
  LOCAL: 'Local',
};

// Form steps
export const STEPS = {
  TYPE_SELECTION: 1,
  DEPARTMENT_SELECTION: 2,
  FORM_TYPE_SELECTION: 3,
  FORM_ENTRY: 4,
  PACKING_LIST_CREATION: 5,
};
