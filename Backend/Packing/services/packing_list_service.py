from database import get_packinglist_connection
from Packing.models.packing_list import PackingListCreate
from typing import Optional

def create_packing_list_tables(cursor):
    """Create packing list tables if they don't exist"""
    create_table_query = """
    CREATE TABLE IF NOT EXISTS packing_lists (
        id INT AUTO_INCREMENT PRIMARY KEY,
        type VARCHAR(50) NOT NULL,
        department VARCHAR(50) NOT NULL,
        customer_name VARCHAR(255),
        reference_no VARCHAR(100),
        remarks TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
    )
    """
    cursor.execute(create_table_query)
    
    create_items_table_query = """
    CREATE TABLE IF NOT EXISTS packing_list_items (
        id INT AUTO_INCREMENT PRIMARY KEY,
        packing_list_id INT NOT NULL,
        item_name VARCHAR(255) NOT NULL,
        quantity INT NOT NULL,
        description TEXT,
        unit VARCHAR(50),
        FOREIGN KEY (packing_list_id) REFERENCES packing_lists(id) ON DELETE CASCADE
    )
    """
    cursor.execute(create_items_table_query)

def insert_packing_list(data: PackingListCreate):
    """Insert a new packing list into the database"""
    conn = get_packinglist_connection()
    
    try:
        with conn.cursor() as cursor:
            # Create tables if not exists
            create_packing_list_tables(cursor)
            
            # Insert packing list header
            insert_header_query = """
            INSERT INTO packing_lists (type, department, customer_name, reference_no, remarks)
            VALUES (%s, %s, %s, %s, %s)
            """
            cursor.execute(insert_header_query, (
                data.type,
                data.department,
                data.customer_name,
                data.reference_no,
                data.remarks
            ))
            
            packing_list_id = cursor.lastrowid
            
            # Insert packing list items
            if data.items:
                insert_items_query = """
                INSERT INTO packing_list_items (packing_list_id, item_name, quantity, description, unit)
                VALUES (%s, %s, %s, %s, %s)
                """
                for item in data.items:
                    cursor.execute(insert_items_query, (
                        packing_list_id,
                        item.item_name,
                        item.quantity,
                        item.description,
                        item.unit
                    ))
            
            conn.commit()
            return packing_list_id
            
    except Exception as e:
        conn.rollback()
        raise e
    finally:
        conn.close()

def get_packing_lists_data(
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    type: Optional[str] = None,
    department: Optional[str] = None
):
    """Fetch packing lists with optional filters"""
    conn = get_packinglist_connection()
    
    try:
        with conn.cursor() as cursor:
            # Build query with filters
            query = "SELECT * FROM packing_lists WHERE 1=1"
            params = []
            
            if start_date and end_date:
                query += " AND DATE(created_at) BETWEEN %s AND %s"
                params.extend([start_date, end_date])
            
            if type:
                query += " AND type = %s"
                params.append(type)
            
            if department:
                query += " AND department = %s"
                params.append(department)
            
            query += " ORDER BY created_at DESC"
            
            cursor.execute(query, params)
            packing_lists = cursor.fetchall()
            
            # Fetch items for each packing list
            for pl in packing_lists:
                cursor.execute(
                    "SELECT * FROM packing_list_items WHERE packing_list_id = %s",
                    (pl['id'],)
                )
                pl['items'] = cursor.fetchall()
            
            return packing_lists
            
    except Exception as e:
        raise e
    finally:
        conn.close()

def get_packing_lists_for_export(
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    type: Optional[str] = None,
    department: Optional[str] = None
):
    """Fetch packing lists data for Excel export"""
    conn = get_packinglist_connection()
    
    try:
        with conn.cursor() as cursor:
            # Build query with filters
            query = """
            SELECT 
                pl.id,
                pl.type,
                pl.department,
                pl.customer_name,
                pl.reference_no,
                pl.remarks,
                pl.created_at,
                pli.item_name,
                pli.quantity,
                pli.description,
                pli.unit
            FROM packing_lists pl
            LEFT JOIN packing_list_items pli ON pl.id = pli.packing_list_id
            WHERE 1=1
            """
            params = []
            
            if start_date and end_date:
                query += " AND DATE(pl.created_at) BETWEEN %s AND %s"
                params.extend([start_date, end_date])
            
            if type:
                query += " AND pl.type = %s"
                params.append(type)
            
            if department:
                query += " AND pl.department = %s"
                params.append(department)
            
            query += " ORDER BY pl.created_at DESC, pl.id"
            
            cursor.execute(query, params)
            results = cursor.fetchall()
            
            return results
            
    except Exception as e:
        raise e
    finally:
        conn.close()

def get_packing_list_statistics():
    """Get statistics for packing lists"""
    conn = get_packinglist_connection()
    
    try:
        with conn.cursor() as cursor:
            # Get counts by type and department
            cursor.execute("""
                SELECT 
                    type,
                    department,
                    COUNT(*) as count
                FROM packing_lists
                GROUP BY type, department
            """)
            
            stats = cursor.fetchall()
            return stats
            
    except Exception as e:
        raise e
    finally:
        conn.close()
