from flask import Flask, render_template, request, redirect, send_file
import sqlite3
from datetime import datetime
import pandas as pd
import io

app = Flask(__name__)

def get_db_connection():
    conn = sqlite3.connect('factory_data.db')
    conn.row_factory = sqlite3.Row
    return conn

def calculate_optimized_output(product_row, manpower):
    caps = {
        "Strip Checking": product_row['strip_checking'], 
        "IFC Making": product_row['ifc_making'], 
        "Strip Insertion": product_row['strip_insertion'], 
        "Leaflet Insertion": product_row['leaflet_insertion'], 
        "IFC Closing": product_row['ifc_closing']
    }
    assignment = {s: 0 for s in caps}
    for _ in range(manpower):
        btl = min(assignment, key=lambda k: assignment[k] * caps[k])
        assignment[btl] += 1
    units_per_hr = min([assignment[s] * caps[s] for s in caps])
    return units_per_hr, assignment

@app.route('/')
def index():
    conn = get_db_connection()
    products = conn.execute('SELECT product_name FROM product_master').fetchall()
    conn.close()
    return render_template('index.html', products=products)

@app.route('/optimize', methods=['POST'])
def optimize():
    p_name = request.form['product_name']
    manpower = int(request.form['total_manpower'])
    conn = get_db_connection()
    p = conn.execute('SELECT * FROM product_master WHERE product_name=?', (p_name,)).fetchone()
    conn.close()
    u_per_hr, assignment = calculate_optimized_output(p, manpower)
    shippers = round(u_per_hr / max(1, p['shipper_size']), 2)
    return render_template('result.html', product=p_name, assignment=assignment, throughput=int(u_per_hr), shippers_per_hr=shippers, total_manpower=manpower)

@app.route('/save_log', methods=['POST'])
def save_log():
    p_name = request.form['product_name']
    belt_no = request.form['belt_number']
    manpower = int(request.form['manpower'])
    start_t, end_t = request.form['start_time'], request.form['end_time']
    downtime = float(request.form.get('downtime', 0) or 0)
    actual_shippers = int(request.form['actual_shippers'])
    comments = request.form.get('comments', '')

    t1, t2 = datetime.strptime(start_t, '%H:%M'), datetime.strptime(end_t, '%H:%M')
    total_time_hr = (t2 - t1).seconds / 3600
    net_time_hr = total_time_hr - (downtime / 60)
    if net_time_hr < 0: net_time_hr = 0

    conn = get_db_connection()
    p = conn.execute('SELECT * FROM product_master WHERE product_name=?', (p_name,)).fetchone()
    actual_units = actual_shippers * p['shipper_size']
    u_per_hr, _ = calculate_optimized_output(p, manpower)
    ideal_total = int(u_per_hr * net_time_hr)
    eff = round((actual_units / ideal_total) * 100, 2) if ideal_total > 0 else 0

    conn.execute('''INSERT INTO production_history 
                    (date, product_name, belt_number, manpower, start_time, end_time, 
                     up_time_mins, downtime_mins, actual_shippers, actual_output, 
                     ideal_output, efficiency_pct, comments) 
                    VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)''', 
                 (datetime.now().strftime("%Y-%m-%d"), p_name, belt_no, manpower, 
                  start_t, end_t, total_time_hr*60, downtime, actual_shippers, 
                  actual_units, ideal_total, eff, comments))
    conn.commit()
    conn.close()
    return redirect('/history')

@app.route('/history')
def history():
    conn = get_db_connection()
    logs = conn.execute('SELECT * FROM production_history ORDER BY id DESC').fetchall()
    conn.close()
    return render_template('history.html', logs=logs)

@app.route('/delete/<int:id>')
def delete_record(id):
    conn = get_db_connection()
    conn.execute('DELETE FROM production_history WHERE id = ?', (id,))
    conn.commit()
    conn.close()
    return redirect('/history')

@app.route('/export')
def export_excel():
    conn = get_db_connection()
    query = "SELECT date, belt_number, product_name, manpower, up_time_mins, downtime_mins, actual_shippers, actual_output, ideal_output, efficiency_pct, comments FROM production_history"
    df = pd.read_sql_query(query, conn)
    conn.close()
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine='xlsxwriter') as writer:
        df.to_excel(writer, index=False, sheet_name='Production_Logs')
    output.seek(0)
    return send_file(output, download_name=f"Production_Report_{datetime.now().strftime('%Y-%m-%d')}.xlsx", as_attachment=True)

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)