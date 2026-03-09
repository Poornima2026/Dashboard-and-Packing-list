# ptodt_tracker.py

from fastapi import APIRouter, File, UploadFile, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from database import get_visitorpass_connection
from utils.excel_exporter import generate_excel
import tempfile
import numpy as np
from datetime import datetime
import pandas as pd
import io
import os

router = APIRouter()

@router.post("/ptodt-tracker/upload")
async def upload_ptodt_tracker_report(file: UploadFile = File(...)):
    """
    Upload Excel file with work order numbers and generate Production to Dispatch Tracker Report
    Excel file should have work order numbers in column A or "Works Order No" column
    """
    # 1. Read Excel file
    contents = await file.read()
    if not file.filename or not file.filename.endswith(('.xlsx', '.xls')):
        raise HTTPException(status_code=400, detail="Only Excel files (.xlsx, .xls) are supported.")
    
    try:
        df = pd.read_excel(io.BytesIO(contents), engine="openpyxl")
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to read Excel file: {str(e)}")
    
    # 2. Extract work order numbers
    workorders = []
    
    # Try different column names for work order numbers
    possible_columns = ["Works Order No", "workorderno", "Work Order No", "WO Number", "WorkOrderNo"]
    
    for col in possible_columns:
        if col in df.columns:
            workorders = df[col].dropna().astype(str).str.strip().unique().tolist()
            break
    
    # If no standard column found, try column A (first column)
    if not workorders and len(df.columns) > 0:
        workorders = df.iloc[:, 0].dropna().astype(str).str.strip().unique().tolist()
    
    if not workorders:
        raise HTTPException(status_code=400, detail="No valid work order numbers found in the Excel file. Please ensure column A or 'Works Order No' column contains work order numbers.")
    
    # Create placeholders for IN clause
    placeholders = ','.join(['%s'] * len(workorders))
    
    conn = get_visitorpass_connection()
    result = {}

    query = f"""
        SELECT
            workorderno AS "Work Order No",
            
            -- Latest metadata from the WO
            MAX(tracking_des) AS "Tracking Description",
            
            -- Stage-wise scan times (first scan at each stage)
            MIN(CASE 
                    WHEN iptables_id = 28 AND scan_departments_id = 47 AND departments_id = 25 
                    THEN created_at 
                END) AS "Focus planner In Time",
            
            MIN(CASE 
                    WHEN iptables_id = 28 AND scan_departments_id = 48 AND departments_id = 26 
                    THEN created_at 
                END) AS "Planning Screen In Time",
            
            MIN(CASE 
                    WHEN (iptables_id IS NULL 
                     AND scan_departments_id = 33 
                     AND departments_id = 33 
                     AND scan_departments_id IS NOT NULL 
                     AND departments_id IS NOT NULL)
                      OR (iptables_id = 34 AND scan_departments_id = 33 AND departments_id = 18)
                    THEN created_at 
                END) AS "Thermal In Time",
            
            MIN(CASE 
                    WHEN (iptables_id = 28 AND scan_departments_id = 49 AND departments_id = 18)
                      OR (iptables_id = 40 AND scan_departments_id = 49 AND departments_id = 18)
                    THEN created_at 
                END) AS "HT In Time",
            
            MIN(CASE 
                    WHEN (iptables_id = 67 AND scan_departments_id = 78 AND departments_id = 17)
                      OR (iptables_id = 27 AND scan_departments_id = 31 AND departments_id = 18)
                    THEN created_at 
                END) AS "Offset planner In Time",
            
            MIN(CASE 
                    WHEN iptables_id = 67 AND scan_departments_id = 78 AND departments_id = 35 
                    THEN created_at 
                END) AS "Digital planner In Time",
            
            MIN(CASE 
                    WHEN iptables_id = 44 AND scan_departments_id = 44 AND departments_id = 44 
                    THEN created_at 
                END) AS "RFID In Time",
            
            MIN(CASE 
                    WHEN iptables_id = 32 AND scan_departments_id = 34 
                    THEN created_at 
                END) AS "Dispatch In Time",
            
            MIN(CASE 
                    WHEN iptables_id = 39 AND scan_departments_id = 52 AND departments_id = 18
                    THEN created_at 
                END) AS "Other Stage In Time"
            
        FROM ordertrackings
        WHERE workorderno IN ({placeholders})
          AND (
                (iptables_id IN (28, 67, 64, 44, 32, 39, 34, 40, 27))
                OR (iptables_id IS NULL AND scan_departments_id IS NOT NULL AND departments_id IS NOT NULL)
              )
          AND (
                tracking_des_b IS NULL OR LOWER(tracking_des_b) NOT LIKE %s
             )
        GROUP BY workorderno
        ORDER BY workorderno
    """

    with conn:
        with conn.cursor() as cursor:
            cursor.execute(query, workorders + ['%cancelled%'])
            rows = cursor.fetchall()
            
            # Add Lead Time calculation to each row
            processed_rows = []
            for row in rows:
                row_dict = dict(row)
                
                # Calculate Lead Time from earliest production stage to Dispatch
                wo_number = row_dict.get("Work Order No")
                
                # Get all scan points
                thermal_time = row_dict.get("Thermal In Time")
                dispatch_time = row_dict.get("Dispatch In Time")
                focus_time = row_dict.get("Focus planner In Time")
                planning_screen_time = row_dict.get("Planning Screen In Time")
                ht_time = row_dict.get("HT In Time")
                offset_time = row_dict.get("Offset planner In Time")
                digital_time = row_dict.get("Digital planner In Time")
                rfid_time = row_dict.get("RFID In Time")
                other_time = row_dict.get("Other Stage In Time")
                
                print(f"DEBUG: Processing WO {wo_number}")
                print(f"DEBUG: Thermal In Time = {thermal_time}")
                print(f"DEBUG: Focus planner In Time = {focus_time}")
                print(f"DEBUG: Planning Screen In Time = {planning_screen_time}")
                print(f"DEBUG: HT In Time = {ht_time}")
                print(f"DEBUG: Offset planner In Time = {offset_time}")
                print(f"DEBUG: Digital planner In Time = {digital_time}")
                print(f"DEBUG: RFID In Time = {rfid_time}")
                print(f"DEBUG: Other Stage In Time = {other_time}")
                print(f"DEBUG: Dispatch In Time = {dispatch_time}")
                
                # Find the earliest production stage scan point (start time)
                # Priority order: Focus/Offset/Digital planners (start), then Thermal, HT, RFID, Dispatch
                scan_points = []
                
                # Add planning stages first (they are typically the start)
                if focus_time and focus_time != "1970-01-01 00:00:00":
                    scan_points.append(("Focus Planner", focus_time))
                if planning_screen_time and planning_screen_time != "1970-01-01 00:00:00":
                    scan_points.append(("Planning Screen", planning_screen_time))
                if offset_time and offset_time != "1970-01-01 00:00:00":
                    scan_points.append(("Offset Planner", offset_time))
                if digital_time and digital_time != "1970-01-01 00:00:00":
                    scan_points.append(("Digital Planner", digital_time))
                
                # Add production stages
                if thermal_time and thermal_time != "1970-01-01 00:00:00":
                    scan_points.append(("Thermal", thermal_time))
                if ht_time and ht_time != "1970-01-01 00:00:00":
                    scan_points.append(("HT", ht_time))
                if rfid_time and rfid_time != "1970-01-01 00:00:00":
                    scan_points.append(("RFID", rfid_time))
                if other_time and other_time != "1970-01-01 00:00:00":
                    scan_points.append(("Other Stage", other_time))
                
                if scan_points:
                    try:
                        # Convert all scan points to datetime and find the earliest
                        earliest_scan = None
                        earliest_name = None
                        
                        for name, time_val in scan_points:
                            if isinstance(time_val, str):
                                time_val = datetime.strptime(str(time_val), "%Y-%m-%d %H:%M:%S")
                            elif isinstance(time_val, datetime):
                                pass  # already datetime
                            else:
                                # Handle other datetime types
                                time_val = datetime.fromisoformat(str(time_val))
                            
                            if earliest_scan is None or time_val < earliest_scan:
                                earliest_scan = time_val
                                earliest_name = name
                        
                        print(f"DEBUG: WO {wo_number} earliest scan point: {earliest_name} at {earliest_scan}")

                        # Only calculate lead time if we have a valid earliest scan
                        if earliest_scan is not None:
                            # Determine end date
                            end_date = None
                            if dispatch_time and dispatch_time != "1970-01-01 00:00:00":
                                if isinstance(dispatch_time, str):
                                    dispatch_dt = datetime.strptime(str(dispatch_time), "%Y-%m-%d %H:%M:%S")
                                elif isinstance(dispatch_time, datetime):
                                    dispatch_dt = dispatch_time
                                else:
                                    dispatch_dt = datetime.fromisoformat(str(dispatch_time))
                                end_date = dispatch_dt.date()
                                print(f"DEBUG: Using Dispatch date: {end_date}")
                            else:
                                # Use current date if no dispatch time
                                end_date = datetime.now().date()
                                print(f"DEBUG: Using current date (no dispatch): {end_date}")

                            start_date = earliest_scan.date()

                            # Calculate business days (excluding weekends)
                            # Note: np.busday_count counts from start (inclusive) to end (exclusive)
                            # So we need to add 1 day to end to get the correct count
                            lead_time_days = np.busday_count(start_date, end_date)

                            row_dict["Lead Time (Days)"] = int(lead_time_days) if lead_time_days >= 0 else 0
                            print(f"DEBUG: Calculated lead time for WO {wo_number}: {lead_time_days} business days (from {earliest_name} to {'Dispatch' if dispatch_time else 'Current Date'})")
                        else:
                            row_dict["Lead Time (Days)"] = 0
                            print(f"DEBUG: No valid scan times found for WO {wo_number}, setting lead time to 0")
                    except Exception as e:
                        print(f"ERROR: Calculating lead time for WO {wo_number}: {e}")
                        import traceback
                        traceback.print_exc()
                        row_dict["Lead Time (Days)"] = "Error"
                else:
                    # No valid scan points for calculation
                    print(f"DEBUG: WO {wo_number} has no valid scan points for lead time calculation")
                    row_dict["Lead Time (Days)"] = ""
                
                processed_rows.append(row_dict)
            
            result["Production to Dispatch Tracker"] = processed_rows
    
    if not processed_rows:
        raise HTTPException(status_code=404, detail="No data found for the provided work order numbers.")


    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=".xlsx") as tmp:
            generate_excel(result, tmp.name)
            return FileResponse(
                tmp.name, 
                filename="Production_to_Dispatch_Tracker_Report.xlsx", 
                media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
            )
    except Exception as e:
        print(f"ERROR: Failed to generate Excel file: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to generate Excel file: {str(e)}")
