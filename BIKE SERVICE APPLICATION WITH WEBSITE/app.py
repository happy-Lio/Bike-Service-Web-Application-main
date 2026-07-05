from flask import Flask, request, redirect, jsonify, send_from_directory, render_template_string
import sqlite3
import os

app = Flask(__name__, static_folder='.', static_url_path='')

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_FILE = os.path.join(BASE_DIR, 'admin.db')

# Disable browser caching completely so additions appear instantly
@app.after_request
def add_header(response):
    response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
    response.headers["Pragma"] = "no-cache"
    response.headers["Expires"] = "0"
    return response

def init_db():
    with sqlite3.connect(DB_FILE) as conn:
        cursor = conn.cursor()
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS customers (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                cus_id TEXT UNIQUE,
                name TEXT,
                email TEXT,
                contact TEXT,
                service TEXT,
                booked_date TEXT,
                status TEXT DEFAULT 'Waiting'
            )
        ''')
        conn.commit()

init_db()

# Route: Serve your main public index.html landing page
@app.route('/')
def home():
    return send_from_directory(BASE_DIR, 'index.html')

# Open Route: Render customer.html dynamically without any login checks
@app.route('/admin/customer.html')
@app.route('/customer.html')
def customer_page():
    with sqlite3.connect(DB_FILE) as conn:
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM customers")
        db_customers = cursor.fetchall()

        table_rows = ""
    for idx, customer in enumerate(db_customers, start=1):
        # Fallback check to avoid errors if a row has missing properties
        current_status = customer['status'] if 'status' in customer.keys() else 'Waiting'
        
        # DYNAMIC CHECK: If the service is finished, lock the row and hide the dropdown options
        if current_status == "Completed":
            action_cell = """
            <span style="color: #2ecc71; font-weight: bold; display: inline-flex; align-items: center; gap: 5px;">
                ✅ Ready to Deliver
            </span>
            """
        # If the status is Dispatched (fully picked up)
        elif current_status == "Dispatched":
            action_cell = """
            <span style="color: #3498db; font-weight: bold; display: inline-flex; align-items: center; gap: 5px;">
                📦 Fully Dispatched
            </span>
            """
        else:
            # Keep your standard active selection management tool options for un-finished bikes
            action_cell = f"""
            <select onchange="handleAction(this, {customer['id']})" style="padding: 6px; border-radius: 4px; background: #2d2d2d; color: #fff; border: 1px solid #444; cursor: pointer;">
                <option value="Waiting" {"selected" if current_status == "Waiting" else ""}>⏳ Waiting</option>
                <option value="Working" {"selected" if current_status == "Working" else ""}>🛠️ Working</option>
                <option value="Delete" style="color: #DD2F6E; font-weight: bold;">❌ Delete Record</option>
            </select>
            """
        
        table_rows += f"""
        <tr>
            <td>{idx}</td>
            <td>{customer['cus_id']}</td>
            <td>{customer['name']}</td>
            <td>{customer['email']}</td>
            <td>{customer['contact']}</td>
            <td>{customer['service']}</td>
            <td>{customer['booked_date']}</td>
            <td>{action_cell}</td>
        </tr>
        """

    customer_path = os.path.join(BASE_DIR, 'admin', 'customer.html')

    try:
        with open(customer_path, 'r', encoding='utf-8') as f:
            html_content = f.read()
    except FileNotFoundError:
        return f"Error: customer.html file not found inside the 'admin' folder.", 404

    # Inject the dynamic database rows inside your table template
    html_content = html_content.replace('<!-- DYNAMIC_ROWS_PLACEHOLDER -->', table_rows)
    return render_template_string(html_content)

# Route: API Endpoint to create a booking record from the landing page form
@app.route('/api/add-booking', methods=['POST'])
def add_booking():
    name = request.form.get('name')
    email = request.form.get('email')
    contact = request.form.get('contact')
    service = request.form.get('service')
    booked_date = request.form.get('booked_date')

    with sqlite3.connect(DB_FILE) as conn:
        cursor = conn.cursor()
        try:
            cursor.execute("SELECT MAX(CAST(cus_id AS INTEGER)) FROM customers")
            max_id_val = cursor.fetchone()[0]
            
            next_cus_id = str(max_id_val + 1) if max_id_val else "1001"

            cursor.execute("""
                INSERT INTO customers (cus_id, name, email, contact, service, booked_date, status) 
                VALUES (?, ?, ?, ?, ?, ?, 'Waiting')
            """, (next_cus_id, name, email, contact, service, booked_date))
            conn.commit()
            return jsonify({'success': True, 'cus_id': next_cus_id})
        except Exception as e:
            return jsonify({'success': False, 'message': str(e)}), 500

# Route: API Endpoint to delete a booking record instantly
@app.route('/api/delete-customer/<int:id>', methods=['POST'])
def delete_customer(id):
    with sqlite3.connect(DB_FILE) as conn:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM customers WHERE id = ?", (id,))
        conn.commit()
    return jsonify({'success': True})

# Route: API Endpoint to dynamically update customer status values
@app.route('/api/update-status/<int:id>', methods=['POST'])
def update_status(id):
    new_status = request.json.get('status')
    with sqlite3.connect(DB_FILE) as conn:
        cursor = conn.cursor()
        cursor.execute("UPDATE customers SET status = ? WHERE id = ?", (new_status, id))
        conn.commit()
    return jsonify({'success': True})

# Catch-all admin folder router
@app.route('/admin/<path:filename>')
def serve_admin_pages(filename):
    """Dynamically serves any HTML, CSS, or JS file from the admin folder"""
    admin_folder = os.path.join(BASE_DIR, 'admin')
    
    if filename == "customer.html":
        return customer_page()
    if filename == "pending.html":
        return pending_page()
    if filename == "delivery.html":
        return delivery_page()
    # ADD THIS CHECK: Catches the completed page view click
    if filename == "completed.html":
        return completed_page()
        
    return send_from_directory(admin_folder, filename)




def pending_page():
    with sqlite3.connect(DB_FILE) as conn:
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM customers WHERE status IN ('Waiting', 'Working')")
        db_customers = cursor.fetchall()

    table_rows = ""
    for idx, customer in enumerate(db_customers, start=1):
        # Determine the status badge look and if the finish button should appear
        if customer['status'] == 'Working':
            status_badge = """<span class="las la-tools" style="color:#3498db; font-size:30px; vertical-align: middle;"></span> WORKING"""
            # FIXED: Only create the finish button if the status is active/working
            finish_button = f"""
            <a href="#" onclick="finishService({customer['id']}); return false;" style="color:white; background: #2ecc71; padding: 6px 12px; border-radius: 4px; font-weight: bold; font-size: 12px; display: inline-flex; align-items: center; gap: 5px; text-decoration: none;">
                <span class="las la-check-circle" style="font-size: 16px;"></span> Finish
            </a>
            """
        else:
            status_badge = """<span class="las la-clock" style="color:#e67e22; font-size:30px; vertical-align: middle;"></span> WAITING"""
            # No finish button for jobs that haven't started
            finish_button = ""

        table_rows += f"""
        <tr>
            <td>{idx}</td>
            <td>{customer['cus_id']}</td>
            <td>{customer['name']}</td>
            <td>{customer['email']}</td>
            <td>{customer['contact']}</td>
            <td>{customer['service']}</td>
            <td>{status_badge}</td>
                <td style="display: flex; gap: 8px; align-items: stretch; justify-content: flex-start; min-height: 40px;">
               <!-- Dynamic Finish Button (Only appears for Working records) -->
               {finish_button}
               <!-- Delete tool always displays and stays centered vertically -->
               <a href="#" onclick="deletePendingForm({customer['id']}); return false;" style="color:white; background: #DD2F6E; padding: 6px 12px; border-radius: 4px; font-weight: bold; font-size: 12px; display: inline-flex; align-items: center; gap: 5px; text-decoration: none; margin: auto 0;">
                   <span class="las la-trash-alt" style="font-size: 16px;"></span> Delete
               </a>
            </td>

        </tr>
        """

    pending_path = os.path.join(BASE_DIR, 'admin', 'pending.html')

    try:
        with open(pending_path, 'r', encoding='utf-8') as f:
            html_content = f.read()
    except FileNotFoundError:
        return f"Error: pending.html file not found inside the 'admin' folder.", 404

    html_content = html_content.replace('<!-- DYNAMIC_ROWS_PLACEHOLDER -->', table_rows)
    return render_template_string(html_content)



        
    return send_from_directory(admin_folder, filename)
# FILTER ENGINE: Renders delivery.html pulling records marked as Completed
def delivery_page():
    with sqlite3.connect(DB_FILE) as conn:
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        # Querying only completed jobs ready for customer collection
        cursor.execute("SELECT * FROM customers WHERE status = 'Completed'")
        db_customers = cursor.fetchall()

    table_rows = ""
    for idx, customer in enumerate(db_customers, start=1):
        table_rows += f"""
        <tr>
            <td>{idx}</td>
            <td>{customer['cus_id']}</td>
            <td>{customer['name']}</td>
            <td>{customer['email']}</td>
            <td>{customer['contact']}</td>
            <td>{customer['service']}</td>
            <td>
                <span class="las la-clipboard-list" style="color:#DD2F6E; font-size:30px; vertical-align: middle;"></span> 
                READY TO DELIVERY
            </td> 
            <td>
                <!-- FIXED: Wired button directly to our background dispatch status switcher -->
                <a href="#" onclick="dispatchDelivery({customer['id']}); return false;" style="color:white; background: #3498db; padding: 6px 12px; border-radius: 4px; font-weight: bold; font-size: 12px; display: inline-flex; align-items: center; gap: 5px; text-decoration: none;">
                    <span class="las la-receipt" style="font-size: 16px;"></span> Dispatch
                </a>
            </td>
        </tr>
        """

    delivery_path = os.path.join(BASE_DIR, 'admin', 'delivery.html')

    try:
        with open(delivery_path, 'r', encoding='utf-8') as f:
            html_content = f.read()
    except FileNotFoundError:
        return f"Error: delivery.html file not found inside the 'admin' folder.", 404

    # Inject rows into the table placeholder slot
    html_content = html_content.replace('<!-- DYNAMIC_ROWS_PLACEHOLDER -->', table_rows)
    return render_template_string(html_content)

# FILTER ENGINE: Renders completed.html tracking historically dispatched collections
def completed_page():
    with sqlite3.connect(DB_FILE) as conn:
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        # Querying only fully finished and dispatched services
        cursor.execute("SELECT * FROM customers WHERE status = 'Dispatched'")
        db_customers = cursor.fetchall()

    table_rows = ""
    for idx, customer in enumerate(db_customers, start=1):
        table_rows += f"""
        <tr>
            <td>{idx}</td>
            <td>{customer['cus_id']}</td>
            <td>{customer['name']}</td>
            <td>{customer['email']}</td>
            <td>{customer['contact']}</td>
            <td>{customer['service']}</td>
            <td>
                <span class="las la-check-circle" style="color: #2ecc71; font-size:30px; vertical-align: middle;"></span> 
                FULLY DISPATCHED
            </td>
            <td>
                <span style="color: #aaa; font-style: italic; font-size: 13px;">Archived</span>
            </td>
        </tr>
        """

    completed_path = os.path.join(BASE_DIR, 'admin', 'completed.html')

    try:
        with open(completed_path, 'r', encoding='utf-8') as f:
            html_content = f.read()
    except FileNotFoundError:
        return f"Error: completed.html file not found inside the 'admin' folder.", 404

    # Inject table data rows into the placeholder slot
    html_content = html_content.replace('<!-- DYNAMIC_ROWS_PLACEHOLDER -->', table_rows)
    return render_template_string(html_content)



# FIXED: Main startup block safely anchored at the very end of the file
if __name__ == '__main__':
    app.run(debug=True, port=8080)
