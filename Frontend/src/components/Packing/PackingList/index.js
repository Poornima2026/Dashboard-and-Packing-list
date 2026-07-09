import React, { useState, useEffect } from 'react';
import TypeSelection from './components/TypeSelection';
import DepartmentSelection from './components/DepartmentSelection';
import PackingListFormEntry from './components/PackingListFormEntry';
import ExportPFLFormSelection from './components/ExportPFLFormSelection';
import PackingListCreationForm from './components/PackingListCreationForm';
import { STEPS } from './constants';

const PackingListModule = ({ preSelectedType = null, preSelectedDepartment = null }) => {
  const [step, setStep] = useState(STEPS.TYPE_SELECTION);
  const [selectedType, setSelectedType] = useState(preSelectedType);
  const [selectedDepartment, setSelectedDepartment] = useState(preSelectedDepartment);
  const [selectedFormType, setSelectedFormType] = useState(null);

  useEffect(() => {
    if (preSelectedType) {
      setSelectedType(preSelectedType);
      if (preSelectedType === 'Export') {
        setStep(STEPS.FORM_TYPE_SELECTION);
      } else {
        setStep(STEPS.FORM_ENTRY);
      }
    }
  }, [preSelectedType]);

  const handleTypeSelect = (type) => {
    setSelectedType(type);
    if (type === 'Export') {
      setStep(STEPS.FORM_TYPE_SELECTION);
    } else {
      setStep(STEPS.DEPARTMENT_SELECTION);
    }
  };

  const handleDepartmentSelect = (dept) => {
    setSelectedDepartment(dept);
    setStep(STEPS.FORM_ENTRY);
  };

  const handleFormTypeSelect = (formType) => {
    setSelectedFormType(formType);
    if (formType === 'Creating Packing List') {
      setStep(STEPS.PACKING_LIST_CREATION);
    } else {
      setStep(STEPS.FORM_ENTRY);
    }
  };

  const handleBack = () => {
    if (step === STEPS.DEPARTMENT_SELECTION) {
      setSelectedType(null);
      setStep(STEPS.TYPE_SELECTION);
    } else if (step === STEPS.FORM_TYPE_SELECTION) {
      if (preSelectedType) {
        return;
      }
      setSelectedType(null);
      setStep(STEPS.TYPE_SELECTION);
    } else if (step === STEPS.FORM_ENTRY || step === STEPS.PACKING_LIST_CREATION) {
      setSelectedFormType(null);
      setStep(STEPS.FORM_TYPE_SELECTION);
    }
  };

  const handleReset = () => {
    if (preSelectedType) {
      setStep(preSelectedType === 'Export' ? STEPS.FORM_TYPE_SELECTION : STEPS.FORM_ENTRY);
    } else {
      setStep(STEPS.TYPE_SELECTION);
    }
    setSelectedType(preSelectedType);
    setSelectedDepartment(preSelectedDepartment);
    setSelectedFormType(null);
  };

  switch (step) {
    case STEPS.TYPE_SELECTION:
      return <TypeSelection onSelect={handleTypeSelect} />;

    case STEPS.DEPARTMENT_SELECTION:
      return (
        <DepartmentSelection
          selectedType={selectedType}
          onSelect={handleDepartmentSelect}
          onBack={handleBack}
        />
      );

    case STEPS.FORM_TYPE_SELECTION:
      return (
        <ExportPFLFormSelection
          onSelect={handleFormTypeSelect}
          onBack={handleBack}
        />
      );

    case STEPS.FORM_ENTRY:
      return (
        <PackingListFormEntry
          selectedType={selectedType}
          selectedDepartment={selectedDepartment}
          selectedFormType={selectedFormType}
          onBack={handleBack}
          onReset={handleReset}
          onSuccess={handleReset}
        />
      );

    case STEPS.PACKING_LIST_CREATION:
      return (
        <PackingListCreationForm
          selectedType={selectedType}
          selectedDepartment={selectedDepartment}
          onBack={handleBack}
          onReset={handleReset}
          onSuccess={handleReset}
        />
      );

    default:
      return <TypeSelection onSelect={handleTypeSelect} />;
  }
};

export default PackingListModule;
