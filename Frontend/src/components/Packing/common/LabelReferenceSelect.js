import React, { useState, useRef, useEffect, useCallback } from 'react';
import { Select } from 'antd';
import axios from 'axios';
import { API_ENDPOINTS } from '../../../config/api';

/**
 * Searchable label reference dropdown (visitorpass.labelreferences).
 * Type at least 2 characters — e.g. "LB 5731", "5731", or full reference name.
 */
const LabelReferenceSelect = ({
  value,
  onChange,
  placeholder,
  allowClear = true,
  disabled = false,
}) => {
  const [options, setOptions] = useState([]);
  const [loading, setLoading] = useState(false);
  const [searchTerm, setSearchTerm] = useState('');
  const timerRef = useRef(null);

  const loadReferences = useCallback(async (search) => {
    const term = (search || '').trim();
    setSearchTerm(term);

    if (term.length < 2) {
      setOptions(value ? [{ value, label: value }] : []);
      return;
    }

    setLoading(true);
    try {
      const response = await axios.get(API_ENDPOINTS.LABEL_REFERENCES, {
        params: { search: term, limit: 100 },
      });
      const names = response.data?.data || [];
      const next = names.map((name) => ({ value: name, label: name }));
      if (value && !names.includes(value)) {
        next.unshift({ value, label: value });
      }
      setOptions(next);
    } catch (error) {
      console.error('Error loading label references:', error);
      setOptions(value ? [{ value, label: value }] : []);
    } finally {
      setLoading(false);
    }
  }, [value]);

  useEffect(() => {
    if (value) {
      setOptions((prev) => {
        if (prev.some((opt) => opt.value === value)) {
          return prev;
        }
        return [{ value, label: value }, ...prev];
      });
    }
  }, [value]);

  const handleSearch = (text) => {
    if (timerRef.current) {
      clearTimeout(timerRef.current);
    }
    timerRef.current = setTimeout(() => {
      loadReferences(text);
    }, 200);
  };

  const notFoundContent = loading
    ? 'Loading...'
    : searchTerm.length < 2
      ? 'Type at least 2 characters (e.g. LB 5731 or 5731)'
      : `No references found for "${searchTerm}"`;

  return (
    <Select
      showSearch
      allowClear={allowClear}
      disabled={disabled}
      value={value}
      onChange={onChange}
      placeholder={placeholder || 'Type to search reference (e.g. LB 5731)'}
      filterOption={false}
      loading={loading}
      onSearch={handleSearch}
      options={options}
      getPopupContainer={() => document.body}
      dropdownClassName="label-reference-select-dropdown"
      dropdownStyle={{ zIndex: 2000 }}
      notFoundContent={notFoundContent}
    />
  );
};

export default LabelReferenceSelect;
