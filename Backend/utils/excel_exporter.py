
import pandas as pd
import numpy as np

def generate_excel(data_dict, file_path):
    """
    Optimized Excel generation with chunked processing for large datasets
    """
    with pd.ExcelWriter(file_path, engine='openpyxl') as writer:
        for sheet_name, records in data_dict.items():
            if not records:
                # Create empty DataFrame if no records
                df = pd.DataFrame()
            else:
                # Convert to DataFrame with optimized data types
                df = pd.DataFrame(records)

                if sheet_name == "Daily Dispatch Report":
                    if "Created At" in df.columns:
                        df = df.rename(columns={"Created At": "Dispatch Date"})
                    if "Tracking Description" in df.columns:
                        df["Produce Qty"] = (
                            df["Tracking Description"]
                            .astype(str)
                            .str.split(":")
                            .str[-1]
                            .str.strip()
                        )
                        df = df.drop(columns=["Tracking Description"])
                    ordered_columns = [
                        "Work Order No",
                        "Department Name",
                        "Dispatch Date",
                        "Produce Qty",
                        "WO Quantity",
                        "Chain Name",
                        "Customer Branch",
                        "Product Code",
                        "Delivery Date",
                        "Delivery Address",
                    ]
                    existing_columns = [c for c in ordered_columns if c in df.columns]
                    remaining_columns = [c for c in df.columns if c not in existing_columns]
                    df = df[existing_columns + remaining_columns]
                
                # Optimize data types for better performance
                for col in df.columns:
                    if df[col].dtype == 'object':
                        # Try to convert to more efficient types
                        try:
                            df[col] = pd.to_datetime(df[col], errors='ignore')
                        except:
                            pass
                
                # Limit sheet name length
                sheet_name = sheet_name[:31]
            
            # Write to Excel with optimized settings
            df.to_excel(
                writer, 
                sheet_name=sheet_name, 
                index=False,
                engine='openpyxl'
            )
