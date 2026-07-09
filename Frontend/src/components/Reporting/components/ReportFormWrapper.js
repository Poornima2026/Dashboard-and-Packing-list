import React from 'react';
import WastageForm from '../WastageForm';
import OrderTrackingForm from '../OrderTrackingForm';
import OutstandingForm from '../OutstandingForm';
import DailySummaryForm from '../DailySummaryForm';
import CalloutForm from '../CalloutForm';
import CSLeadTimeForm from '../CSLeadTimeForm';
import PtoDTrackerForm from '../PtoDTrackerForm';
import CurrentWorkOrderStatusForm from '../CurrentWorkOrderStatusForm';
import DispatchReportForm from '../DispatchReportForm';
import FSCForm from '../FSCForm';
import '../../../styles/Dashboard.css';

const ReportFormWrapper = ({ selectedReport }) => {
  return (
    <div className="report-wrapper">
      {(() => {
        switch (selectedReport) {
          case 'wastage':
            return <WastageForm />;
          case 'orderTracking':
            return <OrderTrackingForm />;
          case 'outstanding':
            return <OutstandingForm />;
          case 'summary': 
            return <DailySummaryForm />;
           case 'callout':
            return <CalloutForm />; 
            case 'csleadtime':
            return <CSLeadTimeForm />;
            case 'ptodt':
            return <PtoDTrackerForm />;
            case 'currentWorkOrder':
            return <CurrentWorkOrderStatusForm />;
          case 'dispatchReport':
            return <DispatchReportForm />;
          case 'fsc':
            return <FSCForm />;
          default:
            return <div>Select a report from the sidebar.</div>;
        }
      })()}
    </div>
  );
};

export default ReportFormWrapper;
