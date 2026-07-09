import {
  ExperimentOutlined,
  FireOutlined,
  BarcodeOutlined,
  PrinterOutlined,
} from '@ant-design/icons';

// All packing list departments (codes match database)
export const DEPARTMENTS = [
  { key: 'PFL', code: 'PFL', label: '01. PFL', displayName: 'PFL', icon: ExperimentOutlined },
  { key: 'HT', code: 'HT', label: '02. Heatseal', displayName: 'Heatseal', icon: FireOutlined },
  { key: 'OFFSET', code: 'OFFSET', label: '03. Offset', displayName: 'Offset', icon: PrinterOutlined },
  { key: 'THERMAL', code: 'THERMAL', label: '04. Thermal', displayName: 'Thermal', icon: FireOutlined },
  { key: 'RFID', code: 'RFID', label: '05. RFID', displayName: 'RFID', icon: BarcodeOutlined },
];

export const getDepartmentLabel = (code) => {
  const dept = DEPARTMENTS.find((d) => d.code === code);
  return dept ? dept.displayName : code || '-';
};

// Shared inner box type lists
export const PFL_INNER_BOX_TYPES = ['Kandy', 'Small', 'Bodyline', 'Large'];
/** Heatseal rolls: single config — qty only (e.g. 500 labels per roll) */
export const HEATSEAL_ROLL_TYPE = 'Roll';
export const THERMAL_ROLL_TYPES = ['Large Roll', 'Medium Rolls', 'Small Rolls'];

// Inner box rules per department
export const INNER_BOX_CONFIG = {
  PFL: {
    enabled: true,
    sectionTitle: 'Inner Box Details',
    typeColumnTitle: 'Box Type',
    types: PFL_INNER_BOX_TYPES,
    showOuterSubBox: true,
    outerSubBoxTitle: 'Inner Box Type',
  },
  HT: {
    enabled: true,
    twoStep: true,
    rollsSingleType: true,
    sectionTitle: 'Inner Box Details — Box & Rolls',
    packingMethods: ['Box', 'Rolls'],
    typesByMethod: {
      Box: PFL_INNER_BOX_TYPES,
      Rolls: [HEATSEAL_ROLL_TYPE],
    },
    showOuterSubBox: true,
    outerSubBoxTitle: 'Inner Box Type',
    outerSubBoxGrouped: true,
  },
  THERMAL: {
    enabled: true,
    rollsOnly: true,
    sectionTitle: 'Inner Box Details — Rolls',
    typeColumnTitle: 'Roll Type',
    types: THERMAL_ROLL_TYPES,
    showOuterSubBox: true,
    outerSubBoxTitle: 'Roll Type',
  },
  OFFSET: {
    enabled: false,
    qtyWiseOnly: true,
    sectionTitle: 'Inner Box Details',
    showOuterSubBox: false,
  },
  RFID: {
    enabled: false,
    qtyWiseOnly: true,
    sectionTitle: 'Inner Box Details',
    showOuterSubBox: false,
  },
};

export const getInnerBoxConfig = (departmentCode) => {
  return INNER_BOX_CONFIG[departmentCode] || INNER_BOX_CONFIG.PFL;
};

/** Options for outer box → inner type allocation column */
export const getOuterSubBoxOptions = (departmentCode) => {
  const config = getInnerBoxConfig(departmentCode);
  if (!config.enabled || !config.showOuterSubBox) return null;

  if (config.outerSubBoxGrouped && config.typesByMethod) {
    return {
      grouped: true,
      groups: [
        { label: 'Box', options: config.typesByMethod.Box || [] },
        { label: 'Rolls', options: config.typesByMethod.Rolls || [] },
      ],
    };
  }

  return {
    grouped: false,
    options: config.types || [],
  };
};

/** Parse saved inner box row for edit (Heatseal two-step fields). */
export const parseInnerBoxForEdit = (item, departmentCode) => {
  const boxType = item.box_type || '';
  const subBox = item.sub_box || '';
  const unit = item.unit || '';

  if (departmentCode === 'HT') {
    if (subBox === 'Box' || subBox === 'Rolls') {
      if (subBox === 'Rolls') {
        return { packingMethod: 'Rolls', boxType: HEATSEAL_ROLL_TYPE };
      }
      return { packingMethod: subBox, boxType };
    }
    if (unit === 'Rolls') {
      return { packingMethod: 'Rolls', boxType: HEATSEAL_ROLL_TYPE };
    }
    if (PFL_INNER_BOX_TYPES.includes(boxType) || unit === 'Boxes') {
      return { packingMethod: 'Box', boxType };
    }
    if (boxType === 'Box' || boxType === 'Rolls') {
      return { packingMethod: boxType, boxType: boxType === 'Rolls' ? HEATSEAL_ROLL_TYPE : '' };
    }
  }
  if (departmentCode === 'THERMAL' && (THERMAL_ROLL_TYPES.includes(boxType) || unit === 'Rolls')) {
    return { packingMethod: '', boxType };
  }
  return { packingMethod: '', boxType };
};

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
