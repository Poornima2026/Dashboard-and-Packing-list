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

  // If both type and department are pre-selected, go to form type selection for Export PFL
  useEffect(() => {
    if (preSelectedType && preSelectedDepartment) {
      setSelectedType(preSelectedType);
      setSelectedDepartment(preSelectedDepartment);
      // For Export PFL, show form type selection, otherwise go directly to form
      if (preSelectedType === 'Export' && preSelectedDepartment === 'PFL') {
        setStep(STEPS.FORM_TYPE_SELECTION);
      } else {
        setStep(STEPS.FORM_ENTRY);
      }
    } else if (preSelectedType) {
      setSelectedType(preSelectedType);
      setStep(STEPS.DEPARTMENT_SELECTION);
    }
  }, [preSelectedType, preSelectedDepartment]);

  // Handle type selection
  const handleTypeSelect = (type) => {
    setSelectedType(type);
    setStep(STEPS.DEPARTMENT_SELECTION);
  };

  // Handle department selection
  const handleDepartmentSelect = (dept) => {
    setSelectedDepartment(dept);
    // For Export PFL, show form type selection, otherwise go directly to form
    if (selectedType === 'Export' && dept === 'PFL') {
      setStep(STEPS.FORM_TYPE_SELECTION);
    } else {
      setStep(STEPS.FORM_ENTRY);
    }
  };

  // Handle form type selection
  const handleFormTypeSelect = (formType) => {
    setSelectedFormType(formType);
    if (formType === 'Creating Packing List') {
      setStep(STEPS.PACKING_LIST_CREATION);
    } else {
      setStep(STEPS.FORM_ENTRY);
    }
  };

  // Go back to previous step
  const handleBack = () => {
    if (step === STEPS.DEPARTMENT_SELECTION) {
      setSelectedType(null);
      setStep(STEPS.TYPE_SELECTION);
    } else if (step === STEPS.FORM_TYPE_SELECTION) {
      setSelectedDepartment(null);
      setStep(STEPS.DEPARTMENT_SELECTION);
    } else if (step === STEPS.FORM_ENTRY || step === STEPS.PACKING_LIST_CREATION) {
      // If we're in form entry or packing list creation and it's Export PFL, go back to form type selection
      if (selectedType === 'Export' && selectedDepartment === 'PFL') {
        setSelectedFormType(null);
        setStep(STEPS.FORM_TYPE_SELECTION);
      } else {
        setSelectedDepartment(null);
        setStep(STEPS.DEPARTMENT_SELECTION);
      }
    }
  };

  // Reset to initial state
  const handleReset = () => {
    setStep(STEPS.TYPE_SELECTION);
    setSelectedType(null);
    setSelectedDepartment(null);
    setSelectedFormType(null);
  };

  // Render current step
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
