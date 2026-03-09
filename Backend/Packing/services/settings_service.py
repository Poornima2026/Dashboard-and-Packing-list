from database import get_packinglist_connection
from Packing.models.settings import CustomerCreate, CustomerUpdate
from typing import List, Dict, Any, Optional

def create_customers_table():
    """Create customers table if it doesn't exist"""
    conn = get_packinglist_connection()
    try:
        with conn.cursor() as cursor:
            create_table_sql = """
            CREATE TABLE IF NOT EXISTS customers (
                id INT AUTO_INCREMENT PRIMARY KEY,
                customer_name VARCHAR(255) NOT NULL,
                account_no VARCHAR(100) UNIQUE,
                address TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                INDEX idx_customer_name (customer_name),
                INDEX idx_account_no (account_no)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
            """
            cursor.execute(create_table_sql)
            conn.commit()
    finally:
        conn.close()

def create_customer(customer_data: CustomerCreate) -> Dict[str, Any]:
    """Create a new customer"""
    conn = get_packinglist_connection()
    try:
        with conn.cursor() as cursor:
            insert_sql = """
            INSERT INTO customers (customer_name, account_no, address)
            VALUES (%s, %s, %s)
            """
            cursor.execute(insert_sql, (
                customer_data.customer_name,
                customer_data.account_no,
                customer_data.address
            ))
            conn.commit()
            customer_id = cursor.lastrowid
            
            # Fetch the created customer
            cursor.execute("SELECT * FROM customers WHERE id = %s", (customer_id,))
            customer = cursor.fetchone()
            return customer
    finally:
        conn.close()

def get_all_customers() -> List[Dict[str, Any]]:
    """Get all customers"""
    conn = get_packinglist_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("SELECT * FROM customers ORDER BY created_at DESC")
            customers = cursor.fetchall()
            return customers
    finally:
        conn.close()

def get_customer_by_id(customer_id: int) -> Optional[Dict[str, Any]]:
    """Get a customer by ID"""
    conn = get_packinglist_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("SELECT * FROM customers WHERE id = %s", (customer_id,))
            customer = cursor.fetchone()
            return customer
    finally:
        conn.close()

def update_customer(customer_id: int, customer_data: CustomerUpdate) -> Optional[Dict[str, Any]]:
    """Update a customer"""
    conn = get_packinglist_connection()
    try:
        with conn.cursor() as cursor:
            # Build update query dynamically based on provided fields
            update_fields = []
            values = []
            
            if customer_data.customer_name is not None:
                update_fields.append("customer_name = %s")
                values.append(customer_data.customer_name)
            
            if customer_data.account_no is not None:
                update_fields.append("account_no = %s")
                values.append(customer_data.account_no)
            
            if customer_data.address is not None:
                update_fields.append("address = %s")
                values.append(customer_data.address)
            
            if not update_fields:
                return get_customer_by_id(customer_id)
            
            values.append(customer_id)
            update_sql = f"UPDATE customers SET {', '.join(update_fields)} WHERE id = %s"
            cursor.execute(update_sql, values)
            conn.commit()
            
            return get_customer_by_id(customer_id)
    finally:
        conn.close()

def delete_customer(customer_id: int) -> bool:
    """Delete a customer"""
    conn = get_packinglist_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("DELETE FROM customers WHERE id = %s", (customer_id,))
            conn.commit()
            return cursor.rowcount > 0
    finally:
        conn.close()


# ==================== LABEL WEIGHT MASTER ====================

def create_label_weight_master_table():
    """Create label_weight_master table if it doesn't exist"""
    conn = get_packinglist_connection()
    try:
        with conn.cursor() as cursor:
            create_table_sql = """
            CREATE TABLE IF NOT EXISTS label_weight_master (
                id INT AUTO_INCREMENT PRIMARY KEY,
                reference VARCHAR(255) NOT NULL,
                label_name VARCHAR(255) NOT NULL,
                label_type VARCHAR(255) NOT NULL,
                per_weight DECIMAL(10,4) NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                INDEX idx_reference (reference)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
            """
            cursor.execute(create_table_sql)
            conn.commit()
    finally:
        conn.close()


def create_label_weight(label_data) -> Dict[str, Any]:
    """Create a new label weight entry"""
    conn = get_packinglist_connection()
    try:
        with conn.cursor() as cursor:
            insert_sql = """
            INSERT INTO label_weight_master (reference, label_name, label_type, per_weight)
            VALUES (%s, %s, %s, %s)
            """
            cursor.execute(insert_sql, (
                label_data.reference,
                label_data.label_name,
                label_data.label_type,
                label_data.per_weight
            ))
            conn.commit()
            label_id = cursor.lastrowid
            cursor.execute("SELECT * FROM label_weight_master WHERE id = %s", (label_id,))
            return cursor.fetchone()
    finally:
        conn.close()


def get_all_label_weights() -> List[Dict[str, Any]]:
    """Get all label weight entries"""
    conn = get_packinglist_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("SELECT * FROM label_weight_master ORDER BY reference ASC")
            return cursor.fetchall()
    finally:
        conn.close()


def get_label_weight_by_id(label_id: int) -> Optional[Dict[str, Any]]:
    """Get a label weight by ID"""
    conn = get_packinglist_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("SELECT * FROM label_weight_master WHERE id = %s", (label_id,))
            return cursor.fetchone()
    finally:
        conn.close()


def update_label_weight(label_id: int, label_data) -> Optional[Dict[str, Any]]:
    """Update a label weight"""
    conn = get_packinglist_connection()
    try:
        with conn.cursor() as cursor:
            update_fields = []
            values = []
            if label_data.reference is not None:
                update_fields.append("reference = %s")
                values.append(label_data.reference)
            if label_data.label_name is not None:
                update_fields.append("label_name = %s")
                values.append(label_data.label_name)
            if label_data.label_type is not None:
                update_fields.append("label_type = %s")
                values.append(label_data.label_type)
            if label_data.per_weight is not None:
                update_fields.append("per_weight = %s")
                values.append(label_data.per_weight)
            if not update_fields:
                return get_label_weight_by_id(label_id)
            values.append(label_id)
            update_sql = f"UPDATE label_weight_master SET {', '.join(update_fields)} WHERE id = %s"
            cursor.execute(update_sql, values)
            conn.commit()
            return get_label_weight_by_id(label_id)
    finally:
        conn.close()


def delete_label_weight(label_id: int) -> bool:
    """Delete a label weight"""
    conn = get_packinglist_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("DELETE FROM label_weight_master WHERE id = %s", (label_id,))
            conn.commit()
            return cursor.rowcount > 0
    finally:
        conn.close()

