# master_data.py
# Master Data Management - Upload Excel and save to database

from fastapi import APIRouter, HTTPException, UploadFile, File
from fastapi.responses import FileResponse
from database import get_packinglist_connection
from pydantic import BaseModel
from typing import Optional, List
import pandas as pd
import tempfile
import os
from datetime import datetime

router = APIRouter()

class MasterDataItem(BaseModel):
    department_id: int
    box_category: str  # 'inner' or 'outer'
    sub_type: str  # e.g., 'Kandy', 'Small', 'Large', 'Medium'
    box_type: str  # e.g., 'Standard', 'Custom'
    measurement: str  # dimensions like '30x20x15'
    weight_kg: float
    count: int

class MasterDataCreate(BaseModel):
    items: List[MasterDataItem]

@router.post("/master-data/upload")
async def upload_master_data(file: UploadFile = File(...)):
    """
    Upload Excel file and save master data to database
    Expected Excel columns: Department, Box Category, Sub Type, Box Type, Measurement, Weight (kg), Count
    """
    try:
        # Read the uploaded file
        contents = await file.read()
        
        # Save to temporary file
        with tempfile.NamedTemporaryFile(delete=False, suffix=".xlsx") as tmp:
            tmp.write(contents)
            tmp_path = tmp.name
        
        # Read Excel file
        df = pd.read_excel(tmp_path)
        
        # Clean up temporary file
        os.unlink(tmp_path)
        
        # Validate required columns
        required_columns = ['Department', 'Box Category', 'Sub Type', 'Box Type', 'Measurement', 'Weight (kg)', 'Count']
        missing_columns = [col for col in required_columns if col not in df.columns]
        
        if missing_columns:
            raise HTTPException(
                status_code=400,
                detail=f"Missing required columns: {', '.join(missing_columns)}"
            )
        
        # Connect to database
        conn = get_packinglist_connection()
        inserted_count = 0
        skipped_count = 0
        errors = []
        
        try:
            with conn.cursor() as cursor:
                # Get department mapping
                cursor.execute("SELECT id, name, code FROM departments")
                departments = cursor.fetchall()
                dept_map = {d['name']: d['id'] for d in departments}
                dept_code_map = {d['code']: d['id'] for d in departments}
                
                # Process each row
                for index, row in df.iterrows():
                    try:
                        # Get department_id
                        dept_name = str(row['Department']).strip()
                        department_id = dept_map.get(dept_name) or dept_code_map.get(dept_name)
                        
                        if not department_id:
                            errors.append(f"Row {index + 2}: Unknown department '{dept_name}'")
                            skipped_count += 1
                            continue
                        
                        # Prepare data
                        box_category = str(row['Box Category']).strip().lower()
                        sub_type = str(row['Sub Type']).strip()
                        box_type = str(row['Box Type']).strip()
                        measurement = str(row['Measurement']).strip()
                        weight_kg = float(row['Weight (kg)']) if pd.notna(row['Weight (kg)']) else 0.0
                        count = int(row['Count']) if pd.notna(row['Count']) else 0
                        
                        # Insert into database
                        cursor.execute("""
                            INSERT INTO master_data 
                            (department_id, box_category, sub_type, box_type, measurement, weight_kg, count, created_at)
                            VALUES (%s, %s, %s, %s, %s, %s, %s, NOW())
                        """, (department_id, box_category, sub_type, box_type, measurement, weight_kg, count))
                        
                        inserted_count += 1
                        
                    except Exception as e:
                        errors.append(f"Row {index + 2}: {str(e)}")
                        skipped_count += 1
                        continue
                
                conn.commit()
        
        finally:
            conn.close()
        
        return {
            "success": True,
            "message": f"Successfully uploaded {inserted_count} items",
            "inserted": inserted_count,
            "skipped": skipped_count,
            "errors": errors if errors else None
        }
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error uploading master data: {str(e)}")

@router.get("/master-data")
def get_master_data(
    department_id: Optional[int] = None,
    box_category: Optional[str] = None
):
    """Get all master data with optional filters"""
    conn = get_packinglist_connection()
    try:
        with conn.cursor() as cursor:
            query = """
                SELECT md.*, d.name as department_name, d.code as department_code
                FROM master_data md
                LEFT JOIN departments d ON md.department_id = d.id
                WHERE 1=1
            """
            params = []
            
            if department_id:
                query += " AND md.department_id = %s"
                params.append(department_id)
            
            if box_category:
                query += " AND md.box_category = %s"
                params.append(box_category.lower())
            
            query += " ORDER BY d.name, md.box_category, md.sub_type"
            
            cursor.execute(query, params)
            data = cursor.fetchall()
            
        return {"success": True, "data": data, "count": len(data)}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error fetching master data: {str(e)}")
    finally:
        conn.close()

@router.delete("/master-data/{item_id}")
def delete_master_data(item_id: int):
    """Delete a master data item"""
    conn = get_packinglist_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("DELETE FROM master_data WHERE id = %s", (item_id,))
            conn.commit()

            if cursor.rowcount == 0:
                raise HTTPException(status_code=404, detail="Master data item not found")

        return {"success": True, "message": "Master data item deleted successfully"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error deleting master data: {str(e)}")
    finally:
        conn.close()

@router.put("/master-data/{item_id}")
def update_master_data(item_id: int, item: MasterDataItem):
    """Update a master data item"""
    conn = get_packinglist_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("""
                UPDATE master_data
                SET department_id = %s, box_category = %s, sub_type = %s,
                    box_type = %s, measurement = %s, weight_kg = %s, count = %s
                WHERE id = %s
            """, (item.department_id, item.box_category, item.sub_type,
                  item.box_type, item.measurement, item.weight_kg, item.count, item_id))
            conn.commit()

            if cursor.rowcount == 0:
                raise HTTPException(status_code=404, detail="Master data item not found")

        return {"success": True, "message": "Master data item updated successfully"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error updating master data: {str(e)}")
    finally:
        conn.close()

@router.get("/master-data/download-template")
def download_template():
    """Download Excel template for master data upload"""
    try:
        # Create template DataFrame
        template_data = {
            'Department': ['PFL', 'HT', 'Thermal'],
            'Box Category': ['inner', 'outer', 'inner'],
            'Sub Type': ['Kandy', 'Large', 'Small'],
            'Box Type': ['Standard', 'Standard', 'Standard'],
            'Measurement': ['30x20x15', '50x40x30', '25x15x10'],
            'Weight (kg)': [2.5, 5.0, 1.5],
            'Count': [100, 50, 200]
        }

        df = pd.DataFrame(template_data)

        # Save to temporary file
        with tempfile.NamedTemporaryFile(delete=False, suffix=".xlsx") as tmp:
            df.to_excel(tmp.name, index=False, engine='openpyxl')
            tmp_path = tmp.name

        return FileResponse(
            tmp_path,
            filename="master_data_template.xlsx",
            media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error creating template: {str(e)}")

@router.get("/master-data/export")
def export_master_data(
    department_id: Optional[int] = None,
    box_category: Optional[str] = None
):
    """Export master data to Excel"""
    conn = get_packinglist_connection()
    try:
        with conn.cursor() as cursor:
            query = """
                SELECT
                    d.name as Department,
                    md.box_category as 'Box Category',
                    md.sub_type as 'Sub Type',
                    md.box_type as 'Box Type',
                    md.measurement as Measurement,
                    md.weight_kg as 'Weight (kg)',
                    md.count as Count,
                    md.created_at as 'Created At'
                FROM master_data md
                LEFT JOIN departments d ON md.department_id = d.id
                WHERE 1=1
            """
            params = []

            if department_id:
                query += " AND md.department_id = %s"
                params.append(department_id)

            if box_category:
                query += " AND md.box_category = %s"
                params.append(box_category.lower())

            query += " ORDER BY d.name, md.box_category, md.sub_type"

            cursor.execute(query, params)
            data = cursor.fetchall()

        # Convert to DataFrame
        df = pd.DataFrame(data)

        # Save to temporary file
        with tempfile.NamedTemporaryFile(delete=False, suffix=".xlsx") as tmp:
            df.to_excel(tmp.name, index=False, engine='openpyxl')
            tmp_path = tmp.name

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"master_data_export_{timestamp}.xlsx"

        return FileResponse(
            tmp_path,
            filename=filename,
            media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error exporting master data: {str(e)}")
    finally:
        conn.close()

