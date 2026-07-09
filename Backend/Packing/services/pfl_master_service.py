import pandas as pd
from datetime import datetime
from typing import List, Dict, Optional, Any
import os
import shutil
from database import get_packinglist_connection

class PFLMasterService:
    def __init__(self, master_file_path: str = "Masters/PFLMaster.xlsx"):
        self.master_file_path = master_file_path
        self._initialize_master_file()
    
    def _initialize_master_file(self):
        """Initialize the PFL Master file if it doesn't exist"""
        if not os.path.exists(self.master_file_path):
            # Create directory if it doesn't exist
            os.makedirs(os.path.dirname(self.master_file_path), exist_ok=True)
            self._create_empty_master()
    
    def _create_empty_master(self):
        """Create an empty PFL Master file with the proper Excel format"""
        # Simplified column structure - only essential columns
        columns = [
            'Customer Name',
            'Product Reference',
            'Department',
            'Weight (1000pcs)',
            # Inner Box Quantities
            'Inner Box - Kandy Qty',
            'Inner Box - Small Qty', 
            'Inner Box - Bodyline Qty',
            'Inner Box - Large Qty',
            # Inner Box Dimensions
            'Inner Box - Kandy Dimension',
            'Inner Box - Small Dimension',
            'Inner Box - Bodyline Dimension',
            'Inner Box - Large Dimension',
            # Outer Box Quantities
            'Outer Box - Large Qty',
            'Outer Box - Medium Qty',
            'Outer Box - Small Qty',
            # Outer Box Dimensions
            'Outer Box - Large Dimension',
            'Outer Box - Medium Dimension',
            'Outer Box - Small Dimension',
            'Created -At'
        ]
        
        # Create empty DataFrame with proper columns
        df = pd.DataFrame(columns=columns)
        df.to_excel(self.master_file_path, index=False, engine='openpyxl')
    
    def read_master_data(self) -> pd.DataFrame:
        """Read the PFL Master Excel file into a DataFrame"""
        try:
            if not os.path.exists(self.master_file_path):
                self._create_empty_master()
            df = pd.read_excel(self.master_file_path, engine='openpyxl')
            return df
        except Exception as e:
            raise Exception(f"Error reading PFL Master file: {str(e)}")
    
    def add_packing_list_to_master(self, packing_list_data: Dict) -> bool:
        """Add a new packing list to the database"""
        conn = None
        try:
            # Get database connection
            conn = get_packinglist_connection()
            cursor = conn.cursor()

            # Extract data
            customer_id = packing_list_data.get('customer_id', None)
            customer_name = packing_list_data.get('customer_name', '')
            reference_no = packing_list_data.get('reference_no', '')
            department = packing_list_data.get('department', 'PFL')
            created_by = packing_list_data.get('created_by', 'system')
            form_type = packing_list_data.get('form_type', 'Master Data')

            # Debug logging
            print(f"DEBUG: Received customer_id: {customer_id}, type: {type(customer_id)}")
            print(f"DEBUG: Full packing_list_data: {packing_list_data}")

            # Get department_id from department code
            cursor.execute("SELECT id FROM departments WHERE code = %s", (department,))
            dept_result = cursor.fetchone()
            department_id = dept_result['id'] if dept_result else None

            # Insert into packing_list_master
            cursor.execute("""
                INSERT INTO packing_list_master
                (customer_id, customer_name, reference_no, department_id, department_code, form_type, created_by)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
            """, (customer_id, customer_name, reference_no, department_id, department, form_type, created_by))

            packing_list_id = cursor.lastrowid

            # Process items and insert into packing_list_items
            items_list = packing_list_data.get('items', [])
            print(f"DEBUG: Processing {len(items_list)} items")

            for idx, item in enumerate(items_list):
                print(f"DEBUG: Item {idx + 1}: {item}")

                item_name_full = item.get('item_name', '')
                quantity = item.get('quantity', 0)
                weight = item.get('weight', 0.00)  # Changed from description to weight
                unit = item.get('unit', 'Boxes')

                # Determine box category and extract details
                box_category = None
                box_type = None
                dimension = None
                sub_box = None

                if 'Inner Box' in item_name_full:
                    box_category = 'inner'
                    box_type = item.get('inner_box_size', '')  # e.g., 'Kandy', 'Small', 'Large'
                    dimension = item.get('inner_box_dimension', '')  # e.g., '20(H) * 25(W) * 30(L)'
                    sub_box = item.get('inner_packing_method') or ''
                elif 'Outer Box' in item_name_full:
                    box_category = 'outer'
                    box_type = item.get('outer_box_type', '')  # e.g., 'Large', 'Medium', 'Small'
                    dimension = item.get('outer_box_dimension', '')  # e.g., '25(H) * 30(W) * 40(L)'
                    sub_box = item.get('outer_box_sub_type', '')  # e.g., 'Kandy'

                print(f"DEBUG: Inserting item - box_category: {box_category}, box_type: {box_type}, dimension: {dimension}, quantity: {quantity}")

                # Insert item (removed item_name column)
                cursor.execute("""
                    INSERT INTO packing_list_items
                    (packing_list_id, box_category, box_type, dimension, sub_box,
                     quantity, weight, unit)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                """, (packing_list_id, box_category, box_type, dimension, sub_box,
                      quantity, weight, unit))

                print(f"DEBUG: Item {idx + 1} inserted successfully")

            conn.commit()

            # Also save to Excel for backward compatibility (optional)
            self._save_to_excel_backup(packing_list_data)

            return True

        except Exception as e:
            if conn:
                conn.rollback()
            raise Exception(f"Error adding packing list to database: {str(e)}")
        finally:
            if conn:
                conn.close()

    def _save_to_excel_backup(self, packing_list_data: Dict):
        """Save to Excel as backup (optional)"""
        try:
            # Read existing data
            df = self.read_master_data()

            # Prepare new data for each product reference
            current_date = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

            # Create a single product reference for this form submission
            reference_no = packing_list_data.get('reference_no', '')
            customer_name = packing_list_data.get('customer_name', '')

            # Generate a proper product reference - use only the reference number
            if reference_no:
                product_ref = reference_no
            else:
                product_ref = f"PROD_{customer_name}_{current_date.replace(' ', '_').replace(':', '').replace('-', '')}"

            # Create a single product entry that combines all items
            product_entry = {
                'Customer Name': customer_name,
                'Product Reference': product_ref,
                'Department': packing_list_data.get('department', 'PFL'),
                'Weight (1000pcs)': 0,  # Default weight, can be updated
                'Created -At': current_date,
                # Initialize inner box quantity columns to 0
                'Inner Box - Kandy Qty': 0,
                'Inner Box - Small Qty': 0,
                'Inner Box - Bodyline Qty': 0,
                'Inner Box - Large Qty': 0,
                # Initialize inner box dimension columns
                'Inner Box - Kandy Dimension': '',
                'Inner Box - Small Dimension': '',
                'Inner Box - Bodyline Dimension': '',
                'Inner Box - Large Dimension': '',
                # Initialize outer box quantity columns to 0
                'Outer Box - Large Qty': 0,
                'Outer Box - Medium Qty': 0,
                'Outer Box - Small Qty': 0,
                # Initialize outer box dimension columns
                'Outer Box - Large Dimension': '',
                'Outer Box - Medium Dimension': '',
                'Outer Box - Small Dimension': '',
            }

            # Process all items and update the single product entry
            for item in packing_list_data.get('items', []):
                # Update quantities based on item type
                if 'Inner Box' in item.get('item_name', ''):
                    inner_box_size = item.get('inner_box_size', '')
                    inner_box_dimension = item.get('inner_box_dimension', '')
                    qty = item.get('quantity', 0)

                    if inner_box_size in ['Kandy', 'Small', 'Bodyline', 'Large']:
                        product_entry[f'Inner Box - {inner_box_size} Qty'] = qty
                        # Set dimension - ensure we save the actual dimension value
                        product_entry[f'Inner Box - {inner_box_size} Dimension'] = inner_box_dimension if inner_box_dimension else ''

                elif 'Outer Box' in item.get('item_name', ''):
                    outer_box_type = item.get('outer_box_type', '')
                    outer_box_sub_type = item.get('outer_box_sub_type', '')
                    outer_box_dimension = item.get('outer_box_dimension', '')
                    qty = item.get('quantity', 0)

                    if outer_box_type in ['Large', 'Medium', 'Small']:
                        product_entry[f'Outer Box - {outer_box_type} Qty'] = qty
                        # Set dimension - ensure we save the actual dimension value
                        product_entry[f'Outer Box - {outer_box_type} Dimension'] = outer_box_dimension if outer_box_dimension else ''

            # Add the single product entry to the DataFrame
            new_df = pd.DataFrame([product_entry])
            df = pd.concat([df, new_df], ignore_index=True)

            # Fix dimension columns to prevent NaN values
            dimension_columns = [col for col in df.columns if 'Dimension' in col]
            for col in dimension_columns:
                df[col] = df[col].fillna('').astype(str)
                # Replace 'nan' strings with empty strings
                df[col] = df[col].replace('nan', '')

            # Save updated DataFrame
            df.to_excel(self.master_file_path, index=False, engine='openpyxl')

        except Exception as e:
            # Don't fail if Excel backup fails
            print(f"Warning: Excel backup failed: {str(e)}")
    
    def _extract_product_reference(self, item_name: str) -> str:
        """Extract product reference from item name"""
        # Generate a proper product reference based on the item type and timestamp
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        
        if not item_name:
            return f"PROD_{timestamp}"
        
        # Create a more meaningful product reference
        if 'Inner Box' in item_name:
            box_type = item_name.replace('Inner Box - ', '')
            return f"INNER_{box_type}_{timestamp}"
        elif 'Outer Box' in item_name:
            # Extract both outer box type and sub type
            parts = item_name.replace('Outer Box - ', '').replace(' (', '_').replace(')', '')
            return f"OUTER_{parts}_{timestamp}"
        else:
            return f"PROD_{timestamp}"
    
    def _create_backup(self):
        """Create a backup of the current master file"""
        try:
            if os.path.exists(self.master_file_path):
                backup_dir = os.path.join(os.path.dirname(self.master_file_path), 'backup')
                os.makedirs(backup_dir, exist_ok=True)
                
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                backup_filename = f"PFLMaster_backup_{timestamp}.xlsx"
                backup_path = os.path.join(backup_dir, backup_filename)
                
                shutil.copy2(self.master_file_path, backup_path)
        except Exception as e:
            print(f"Warning: Could not create backup: {str(e)}")
    
    def get_pfl_master_stats(self) -> Dict[str, Any]:
        """Get statistics about the PFL Master data"""
        try:
            df = self.read_master_data()
            
            stats = {
                'total_products': len(df),
                'total_customers': df['Customer Name'].nunique() if 'Customer Name' in df.columns else 0,
                'departments': df['Department'].value_counts().to_dict() if 'Department' in df.columns else {},
                'last_updated': datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            }
            
            return stats
        except Exception as e:
            return {'error': str(e)}
    
    def search_pfl_data(self, search_params: Dict) -> List[Dict[str, Any]]:
        """Search PFL Master data based on parameters"""
        try:
            df = self.read_master_data()
            
            # Apply filters based on search parameters
            if search_params.get('customer_name'):
                customer_series = df['Customer Name'].fillna('').astype(str)  # type: ignore
                customer_mask = customer_series.str.contains(search_params['customer_name'], case=False, na=False)
                df = df[customer_mask]
            
            if search_params.get('product_reference'):
                product_series = df['Product Reference'].fillna('').astype(str)  # type: ignore
                product_mask = product_series.str.contains(search_params['product_reference'], case=False, na=False)
                df = df[product_mask]
            
            if search_params.get('department'):
                dept_mask = df['Department'] == search_params['department']
                df = df[dept_mask]
            
            # Convert to list of dictionaries
            return df.to_dict('records')  # type: ignore
        except Exception as e:
            return []
    
    def export_pfl_master(self) -> str:
        """Export PFL Master data as Excel file"""
        try:
            # Create a temporary file for download
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            export_filename = f"PFLMaster_Export_{timestamp}.xlsx"
            export_path = os.path.join(os.path.dirname(self.master_file_path), export_filename)
            
            # Copy the master file
            shutil.copy2(self.master_file_path, export_path)
            
            return export_path
        except Exception as e:
            raise Exception(f"Error exporting PFL Master: {str(e)}")
    
    def get_master_data_for_forms(self) -> List[Dict[str, Any]]:
        """Get master data for use in other forms"""
        try:
            df = self.read_master_data()
            
            # Filter for master data entries
            master_entries = []
            
            for _, row in df.iterrows():
                entry = {
                    'product_reference': row.get('Product Reference', ''),
                    'customer_name': row.get('Customer Name', ''),
                    'department': row.get('Department', 'PFL'),
                    'weight': row.get('Weight (1000pcs)', 0),
                    'inner_box_quantities': {
                        'Kandy': row.get('Qty per inner Box - Kandy', 0),
                        'Small': row.get('Qty per inner Box - Small', 0),
                        'Bodyline': row.get('Qty per inner Box - Bodyline', 0),
                        'Large': row.get('Qty per inner Box - Large', 0)
                    },
                    'outer_box_quantities': {
                        'Large': {
                            'Kandy': row.get('No of Boxes for outer Box (Large) - Kandy', 0),
                            'Small': row.get('No of Boxes for outer Box (Large) - Small', 0),
                            'Bodyline': row.get('No of Boxes for outer Box (Large) - Bodyline', 0),
                            'Large': row.get('No of Boxes for outer Box (Large) - Large', 0)
                        },
                        'Medium': {
                            'Kandy': row.get('No of Boxes for outer Box (Medium) - Kandy', 0),
                            'Small': row.get('No of Boxes for outer Box (Medium) - Small', 0),
                            'Bodyline': row.get('No of Boxes for outer Box (Medium) - Bodyline', 0),
                            'Large': row.get('No of Boxes for outer Box (Medium) - Large', 0)
                        },
                        'Small': {
                            'Kandy': row.get('No of Boxes for outer Box (Small) - Kandy', 0),
                            'Small': row.get('No of Boxes for outer Box (Small) - Small', 0),
                            'Bodyline': row.get('No of Boxes for outer Box (Small) - Bodyline', 0),
                            'Large': row.get('No of Boxes for outer Box (Small) - Large', 0)
                        }
                    },
                    'created_at': row.get('Created -At', '')
                }
                master_entries.append(entry)
            
            return master_entries
        except Exception as e:
            return []
    
    def get_form_types(self) -> List[str]:
        """Get available form types"""
        return ['Master Data', 'Test 01', 'Test 03']

# Create a global instance
pfl_master_service = PFLMasterService()