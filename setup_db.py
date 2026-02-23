import sqlite3
import pandas as pd
import glob

def build_database():
    # Find any Excel file in the folder
    excel_files = glob.glob("*.xlsx")
    if not excel_files:
        print("❌ Error: No Excel (.xlsx) file found!")
        return
        
    file_path = excel_files[0]
    print(f"📂 Processing: {file_path}")
    
    try:
        df = pd.read_excel(file_path)
        df.columns = [c.strip() for c in df.columns]
        df = df.fillna(0)

        conn = sqlite3.connect('factory_data.db')
        c = conn.cursor()

        # Master Standards Table
        c.execute('DROP TABLE IF EXISTS product_master')
        c.execute('''CREATE TABLE product_master 
                     (product_name TEXT PRIMARY KEY, pack_size TEXT, shipper_size INTEGER, 
                      strip_checking REAL, ifc_making REAL, strip_insertion REAL, 
                      leaflet_insertion REAL, ifc_closing REAL)''')

        # Historical Logs Table (Now including Actual Shippers and Prod Time)
        c.execute('DROP TABLE IF EXISTS production_history')
        c.execute('''CREATE TABLE production_history 
             (id INTEGER PRIMARY KEY AUTOINCREMENT, date TEXT, product_name TEXT, 
              belt_number TEXT, manpower INTEGER, start_time TEXT, end_time TEXT, 
              up_time_mins REAL, downtime_mins REAL, actual_shippers INTEGER, 
              actual_output INTEGER, ideal_output INTEGER, efficiency_pct REAL, 
              comments TEXT)''')

        for _, row in df.iterrows():
            c.execute('''INSERT INTO product_master VALUES (?,?,?,?,?,?,?,?)''', 
                      (row['Product_Name'], row['Pack_Size'], int(row['Shipper_Size']), 
                       row['Strip_Checking'], row['IFC_Making'], row['Strip_Insertion'], 
                       row['Leaflet_Insertion'], row['IFC_Closing']))

        conn.commit()
        conn.close()
        print(f"✅ Success! {len(df)} Products and History Table Ready.")
    except Exception as e:
        print(f"❌ Database Error: {e}")

if __name__ == '__main__':
    build_database()