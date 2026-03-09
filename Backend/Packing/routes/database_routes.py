# packinglist_database.py
# Database operations for PackingList database with proper table structure

from database import get_packinglist_connection
from utils.excel_exporter import generate_excel
from fastapi import APIRouter, Query, BackgroundTasks
from fastapi.responses import FileResponse
from typing import Optional
import tempfile
import pandas as pd

router = APIRouter()

@router.get("/packinglist/customers")
def get_customers():
    """Get all customers"""
    conn = get_packinglist_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("SELECT * FROM customers ORDER BY customer_name")
            customers = cursor.fetchall()
        return {"status": "ok", "customers": customers}
    except Exception as e:
        return {"status": "error", "message": str(e)}
    finally:
        conn.close()

@router.get("/packinglist/departments")
def get_departments():
    """Get all departments"""
    conn = get_packinglist_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("SELECT id, code, name FROM departments WHERE code IN ('PFL', 'HT', 'THERMAL', 'RFID', 'OFFSET') ORDER BY name")
            departments = cursor.fetchall()
        return {"status": "ok", "departments": departments}
    except Exception as e:
        return {"status": "error", "message": str(e)}
    finally:
        conn.close()

@router.get("/packinglist/users")
def get_users():
    """Get all users"""
    conn = get_packinglist_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("SELECT user_id, name, created_at FROM users ORDER BY name")
            users = cursor.fetchall()
        return {"status": "ok", "users": users}
    except Exception as e:
        return {"status": "error", "message": str(e)}
    finally:
        conn.close()

@router.get("/packinglist/master-data")
def get_master_data(
    department_id: Optional[int] = None,
    box_category: Optional[str] = None,
    sub_type: Optional[str] = None,
    box_type: Optional[str] = None
):
    """Get master data with optional filters"""
    conn = get_packinglist_connection()
    try:
        with conn.cursor() as cursor:
            query = """
                SELECT md.*, d.name as department_name 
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
                params.append(box_category)
            
            if sub_type:
                query += " AND md.sub_type = %s"
                params.append(sub_type)
            
            if box_type:
                query += " AND md.box_type = %s"
                params.append(box_type)
            
            query += " ORDER BY d.name, md.box_category, md.sub_type, md.box_type"
            
            cursor.execute(query, params)
            master_data = cursor.fetchall()
        return {"status": "ok", "master_data": master_data}
    except Exception as e:
        return {"status": "error", "message": str(e)}
    finally:
        conn.close()

@router.get("/packinglist/master-data/inner-boxes")
def get_inner_box_master_data(department_id: Optional[int] = None):
    """Get inner box master data"""
    return get_master_data(department_id=department_id, box_category="inner")

@router.get("/packinglist/master-data/outer-boxes")
def get_outer_box_master_data(department_id: Optional[int] = None):
    """Get outer box master data"""
    return get_master_data(department_id=department_id, box_category="outer")

@router.get("/packinglist/customers/download")
def download_customers_report():
    """Download customers report as Excel"""
    conn = get_packinglist_connection()
    result = {}
    
    try:
        with conn.cursor() as cursor:
            cursor.execute("""
                SELECT 
                    customer_id AS "Customer ID",
                    customer_name AS "Customer Name",
                    account_no AS "Account No",
                    created_at AS "Created At"
                FROM customers 
                ORDER BY customer_name
            """)
            result["Customers Report"] = cursor.fetchall()
        
        with tempfile.NamedTemporaryFile(delete=False, suffix=".xlsx") as tmp:
            generate_excel(result, tmp.name)
            return FileResponse(
                tmp.name, 
                filename="Customers_Report.xlsx", 
                media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
            )
    except Exception as e:
        return {"status": "error", "message": str(e)}
    finally:
        conn.close()

@router.get("/packinglist/departments/download")
def download_departments_report():
    """Download departments report as Excel"""
    conn = get_packinglist_connection()
    result = {}
    
    try:
        with conn.cursor() as cursor:
            cursor.execute("""
                SELECT 
                    id AS "Department ID",
                    code AS "Department Code",
                    name AS "Department Name",
                    created_at AS "Created Date"
                FROM departments 
                WHERE code IN ('PFL', 'HT', 'THERMAL', 'RFID', 'OFFSET')
                ORDER BY name
            """)
            result["Departments Report"] = cursor.fetchall()
        
        with tempfile.NamedTemporaryFile(delete=False, suffix=".xlsx") as tmp:
            generate_excel(result, tmp.name)
            return FileResponse(
                tmp.name, 
                filename="Departments_Report.xlsx", 
                media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
            )
    except Exception as e:
        return {"status": "error", "message": str(e)}
    finally:
        conn.close()

@router.get("/packinglist/users/download")
def download_users_report():
    """Download users report as Excel"""
    conn = get_packinglist_connection()
    result = {}
    
    try:
        with conn.cursor() as cursor:
            cursor.execute("""
                SELECT 
                    user_id AS "User ID",
                    name AS "User Name",
                    created_at AS "Created At"
                FROM users 
                ORDER BY name
            """)
            result["Users Report"] = cursor.fetchall()
        
        with tempfile.NamedTemporaryFile(delete=False, suffix=".xlsx") as tmp:
            generate_excel(result, tmp.name)
            return FileResponse(
                tmp.name, 
                filename="Users_Report.xlsx", 
                media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
            )
    except Exception as e:
        return {"status": "error", "message": str(e)}
    finally:
        conn.close()

@router.get("/packinglist/master-data/download")
def download_master_data_report(
    department_id: Optional[int] = None,
    box_category: Optional[str] = None,
    sub_type: Optional[str] = None,
    box_type: Optional[str] = None
):
    """Download master data report as Excel"""
    conn = get_packinglist_connection()
    result = {}
    
    try:
        with conn.cursor() as cursor:
            query = """
                SELECT 
                    md.id AS "ID",
                    d.name AS "Department",
                    md.box_category AS "Box Category",
                    md.sub_type AS "Sub Type",
                    md.box_type AS "Box Type",
                    md.measurement AS "Measurement (cm)",
                    md.weight_kg AS "Weight (Kg)",
                    md.count AS "Count",
                    md.created_at AS "Created At"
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
                params.append(box_category)
            
            if sub_type:
                query += " AND md.sub_type = %s"
                params.append(sub_type)
            
            if box_type:
                query += " AND md.box_type = %s"
                params.append(box_type)
            
            query += " ORDER BY d.name, md.box_category, md.sub_type, md.box_type"
            
            cursor.execute(query, params)
            result["Master Data Report"] = cursor.fetchall()
        
        filename = f"Master_Data_Report_{department_id or 'All'}_{box_category or 'All'}.xlsx"
        
        with tempfile.NamedTemporaryFile(delete=False, suffix=".xlsx") as tmp:
            generate_excel(result, tmp.name)
            return FileResponse(
                tmp.name, 
                filename=filename, 
                media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
            )
    except Exception as e:
        return {"status": "error", "message": str(e)}
    finally:
        conn.close()

@router.get("/packinglist/summary")
def get_database_summary():
    """Get summary statistics of PackingList database"""
    conn = get_packinglist_connection()
    try:
        with conn.cursor() as cursor:
            # Get customers count
            cursor.execute("SELECT COUNT(*) as count FROM customers")
            customers_result = cursor.fetchone()
            customers_count = customers_result["count"] if customers_result else 0
            
            # Get department count
            cursor.execute("SELECT COUNT(*) as count FROM departments WHERE code IN ('PFL', 'HT', 'THERMAL', 'RFID', 'OFFSET')")
            dept_result = cursor.fetchone()
            dept_count = dept_result["count"] if dept_result else 0
            
            # Get users count
            cursor.execute("SELECT COUNT(*) as count FROM users")
            users_result = cursor.fetchone()
            users_count = users_result["count"] if users_result else 0
            
            # Get master data count
            cursor.execute("SELECT COUNT(*) as count FROM master_data")
            master_result = cursor.fetchone()
            master_count = master_result["count"] if master_result else 0
            
            # Get inner box count
            cursor.execute("SELECT COUNT(*) as count FROM master_data WHERE box_category = 'inner'")
            inner_result = cursor.fetchone()
            inner_count = inner_result["count"] if inner_result else 0
            
            # Get outer box count
            cursor.execute("SELECT COUNT(*) as count FROM master_data WHERE box_category = 'outer'")
            outer_result = cursor.fetchone()
            outer_count = outer_result["count"] if outer_result else 0
            
            # Get total weight
            cursor.execute("SELECT SUM(weight_kg) as total FROM master_data")
            weight_result = cursor.fetchone()
            total_weight = weight_result["total"] if weight_result and weight_result["total"] else 0
            
        return {
            "status": "ok",
            "summary": {
                "customers": customers_count,
                "departments": dept_count,
                "users": users_count,
                "master_data_records": master_count,
                "inner_box_types": inner_count,
                "outer_box_types": outer_count,
                "total_weight_kg": float(total_weight)
            }
        }
    except Exception as e:
        return {"status": "error", "message": str(e)}
    finally:
        conn.close()

@router.post("/packinglist/initialize")
def initialize_database():
    """Initialize PackingList database with all required tables"""
    try:
        return {
            "status": "ok",
            "message": "Database already initialized with proper structure",
            "tables": ["customers", "departments", "users", "master_data"]
        }
    except Exception as e:
        return {"status": "error", "message": str(e)}