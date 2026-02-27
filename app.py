from flask import Flask, render_template, request, redirect, url_for, flash
from db_config import get_db_connection
import mysql.connector

app = Flask(__name__)
app.secret_key = 'simple-billing-system-key-123'  


@app.route('/')
def index():
    conn = get_db_connection()
    if not conn:
        return "Database connection error", 500
    
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM products ORDER BY name")
    products = cursor.fetchall()
    cursor.close()
    conn.close()
    
    return render_template('index.html', products=products)

@app.route('/add_product', methods=['GET', 'POST'])
def add_product():
    if request.method == 'POST':
        name = request.form['name']
        price = request.form['price']
        quantity = request.form['quantity']
        
        conn = get_db_connection()
        if not conn:
            flash('Database connection error!', 'error')
            return redirect('/add_product')
        
        cursor = conn.cursor()
        try:
            cursor.execute(
                "INSERT INTO products (name, price, quantity) VALUES (%s, %s, %s)",
                (name, price, quantity)
            )
            conn.commit()
            flash('Product added successfully!', 'success')
        except Exception as e:
            flash(f'Error: {str(e)}', 'error')
        finally:
            cursor.close()
            conn.close()
        
        return redirect('/')
    
    return render_template('add_product.html')

@app.route('/billing', methods=['GET', 'POST'])
def billing():
    conn = get_db_connection()
    if not conn:
        return "Database connection error", 500
    
    cursor = conn.cursor(dictionary=True)
    
    if request.method == 'POST':
        selected_products = request.form.getlist('product')
        
        if not selected_products:
            flash('Please select at least one product!', 'warning')
            return redirect('/billing')
        
        total = 0
        bill_items = []
        out_of_stock = []
        
        
        for p_id in selected_products:
            qty = int(request.form.get(f'qty_{p_id}', 1))
            cursor.execute("SELECT name, price, quantity FROM products WHERE id=%s", (p_id,))
            product = cursor.fetchone()
            
            if product['quantity'] < qty:
                out_of_stock.append(f"{product['name']} (available: {product['quantity']})")
            else:
                subtotal = product['price'] * qty
                total += subtotal
                bill_items.append({
                    'product_id': p_id,
                    'price': product['price'],
                    'quantity': qty,
                    'subtotal': subtotal
                })
        
        if out_of_stock:
            flash('Insufficient stock for: ' + ', '.join(out_of_stock), 'error')
            cursor.close()
            conn.close()
            return redirect('/billing')
        
        
        try:
            
            
            cursor.execute("INSERT INTO bills (total_amount) VALUES (%s)", (total,))
            bill_id = cursor.lastrowid
            
            for item in bill_items:
                cursor.execute(
                    "INSERT INTO bill_items (bill_id, product_id, price, quantity, subtotal) VALUES (%s, %s, %s, %s, %s)",
                    (bill_id, item['product_id'], item['price'], item['quantity'], item['subtotal'])
                )
                cursor.execute(
                    "UPDATE products SET quantity = quantity - %s WHERE id = %s",
                    (item['quantity'], item['product_id'])
                )
            
            conn.commit()
            flash('Bill generated successfully!', 'success')
            cursor.close()
            conn.close()
            return redirect(url_for('view_bill', bill_id=bill_id))
            
        except Exception as e:
            conn.rollback()
            flash(f'Error: {str(e)}', 'error')
            cursor.close()
            conn.close()
            return redirect('/billing')
    
    
    cursor.execute("SELECT * FROM products WHERE quantity > 0 ORDER BY name")
    products = cursor.fetchall()
    cursor.close()
    conn.close()
    
    return render_template('billing.html', products=products)


@app.route('/bill/<int:bill_id>')
def view_bill(bill_id):
    conn = get_db_connection()
    if not conn:
        return "Database connection error", 500
    
    cursor = conn.cursor(dictionary=True)
    
    cursor.execute("SELECT id, total_amount, created_at as bill_date FROM bills WHERE id = %s", (bill_id,))
    bill = cursor.fetchone()
    
    if not bill:
        flash('Bill not found!', 'error')
        return redirect('/')
    
    cursor.execute("""
        SELECT bi.*, p.name as product_name 
        FROM bill_items bi
        JOIN products p ON bi.product_id = p.id
        WHERE bi.bill_id = %s
    """, (bill_id,))
    items = cursor.fetchall()
    
    cursor.close()
    conn.close()
    
    return render_template('view_bill.html', bill=bill, items=items)

# Sales Report
@app.route('/report')
def report():
    conn = get_db_connection()
    if not conn:
        return "Database connection error", 500
    
    cursor = conn.cursor(dictionary=True)
    
    cursor.execute("""
        SELECT 
            COUNT(*) as total_bills,
            COALESCE(SUM(total_amount), 0) as total_revenue,
            COALESCE(AVG(total_amount), 0) as avg_bill_amount
        FROM bills
    """)
    summary = cursor.fetchone()
    
    cursor.execute("""
        SELECT id, created_at as bill_date, total_amount 
        FROM bills 
        ORDER BY created_at DESC 
        LIMIT 10
    """)
    recent_bills = cursor.fetchall()
    
    cursor.execute("""
        SELECT 
            p.name,
            COUNT(bi.id) as times_sold,
            SUM(bi.quantity) as total_quantity,
            SUM(bi.subtotal) as total_revenue
        FROM bill_items bi
        JOIN products p ON bi.product_id = p.id
        GROUP BY p.id, p.name
        ORDER BY total_revenue DESC
        LIMIT 5
    """)
    top_products = cursor.fetchall()
    
    cursor.close()
    conn.close()
    
    return render_template('report.html', 
                         summary=summary, 
                         recent_bills=recent_bills,
                         top_products=top_products)

if __name__ == '__main__':
    app.run(debug=True)