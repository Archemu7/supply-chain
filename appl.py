from flask import Flask, render_template, request, redirect, session, url_for, flash
import pyodbc
from contextlib import contextmanager # Used for safe connection handling

app = Flask(__name__)
app.secret_key = 'my_super_secret_key_12345'

# ----------------------------------------------------------------------
# Database Configuration and Helper Functions
# ----------------------------------------------------------------------

# Centralized connection details
CONNECTION_STRING = (
    'Driver={SQL Server};'
    'Server=Goouravs--PC\\SQLEXPRESS;'
    'Database=SupplyChainMiniDB;'
    'Trusted_Connection=yes;'
)

def get_db_connection():
    """Establishes a new database connection."""
    try:
        # Create a new connection for each request/operation
        return pyodbc.connect(CONNECTION_STRING)
    except pyodbc.Error as e:
        print(f"Database Connection Error: {str(e)}")
        return None

@contextmanager
def db_cursor():
    """Provides a thread-safe connection and cursor."""
    conn = get_db_connection()
    if conn is None:
        # Raise an error if connection fails, letting Flask handle the 500
        raise Exception("Failed to connect to the database.") 
    cursor = conn.cursor()
    try:
        yield cursor
        conn.commit() # Commit changes if successful
    finally:
        conn.close() # Ensure connection is closed

# ----------------------------------------------------------------------
# Registration
# ----------------------------------------------------------------------

@app.route('/register', methods=['GET', 'POST'])
def register():
    """Handles user registration."""
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']

        if not username or not password:
            flash('Both username and password are required.', 'danger')
            return redirect(url_for('register'))

        try:
            with db_cursor() as cursor:
                # 1. Check if username already exists
                cursor.execute("SELECT ID FROM Users WHERE Username = ?", (username,))
                if cursor.fetchone():
                    flash('Username already exists. Please choose a different one.', 'danger')
                    return redirect(url_for('register'))

                # 2. Insert new user
                cursor.execute("INSERT INTO Users (Username, Password) VALUES (?, ?)", (username, password))
                
            flash('Registration successful! Please log in.', 'success')
            return redirect(url_for('login'))

        except Exception as e:
            flash(f"Database Error during registration. Please check the logs.", 'danger')
            print(f"SQL Error: {str(e)}")
            return redirect(url_for('register'))

    return render_template('register.html')


# ----------------------------------------------------------------------
# Login and Authentication
# ----------------------------------------------------------------------

@app.route('/', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        
        conn = get_db_connection()
        if conn is None:
            flash('Database connection failed. Cannot log in.', 'danger')
            return redirect(url_for('login'))
        
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM Users WHERE Username=? AND Password=?", (username, password))
        user = cursor.fetchone()
        conn.close() # Always close the connection

        if user:
            session['username'] = username
            flash(f"Welcome, {username}!", 'success')
            return redirect(url_for('dashboard'))
        else:
            flash("Invalid credentials. Please try again.", 'danger')
            return redirect(url_for('login'))
            
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.pop('username', None)
    flash("You have been logged out.", 'success')
    return redirect(url_for('login'))

# ----------------------------------------------------------------------
# Dashboard
# ----------------------------------------------------------------------

@app.route('/dashboard')
def dashboard():
    if 'username' not in session:
        return redirect(url_for('login'))

    conn = get_db_connection()
    if conn is None:
        flash('Database connection failed.', 'danger')
        return redirect(url_for('login'))
        
    cursor = conn.cursor()
    
    # Safely retrieve counts
    cursor.execute("SELECT COUNT(*) FROM Customers")
    total_customers = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM Products")
    total_products = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM Orders")
    total_orders = cursor.fetchone()[0]
    
    conn.close()

    return render_template('dashboard.html',
                           total_customers=total_customers,
                           total_products=total_products,
                           total_orders=total_orders)

# ----------------------------------------------------------------------
# Customers Management
# ----------------------------------------------------------------------

@app.route('/customers')
def customers():
    if 'username' not in session:
        return redirect(url_for('login'))

    with db_cursor() as cursor:
        cursor.execute("SELECT * FROM Customers")
        customers = cursor.fetchall()
        
    return render_template('customers.html', customers=customers)

@app.route('/add_customer', methods=['GET', 'POST'])
def add_customer():
    if 'username' not in session:
        return redirect(url_for('login'))

    if request.method == 'POST':
        name = request.form['name']
        email = request.form['email']
        address = request.form['address']
        
        try:
            with db_cursor() as cursor:
                cursor.execute("INSERT INTO Customers (Name, Email, Address) VALUES (?, ?, ?)", (name, email, address))
            flash("Customer added successfully.", 'success')
            return redirect(url_for('customers'))
        except Exception as e:
            flash(f"Error adding customer. Check if the email is already in use.", "danger")
            return redirect(url_for('add_customer'))

    return render_template('add_customer.html')

@app.route('/update_customer/<int:id>', methods=['GET', 'POST'])
def update_customer(id):
    if 'username' not in session:
        return redirect(url_for('login'))

    if request.method == 'POST':
        name = request.form['name']
        email = request.form['email']
        address = request.form['address']
        
        try:
            with db_cursor() as cursor:
                cursor.execute("UPDATE Customers SET Name = ?, Email = ?, Address = ? WHERE ID = ?", (name, email, address, id))
            flash("Customer updated successfully.", 'success')
            return redirect(url_for('customers'))
        except Exception as e:
            flash(f"Error updating customer. Check if the email is already in use.", "danger")
            return redirect(url_for('update_customer', id=id))

    # GET request logic
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM Customers WHERE ID = ?", (id,))
    customer = cursor.fetchone()
    conn.close()
        
    return render_template('update_customer.html', customer=customer)

@app.route('/delete_customer/<int:id>')
def delete_customer(id):
    if 'username' not in session:
        return redirect(url_for('login'))
    
    try:
        with db_cursor() as cursor:
            # Check for existing orders before deleting
            cursor.execute("SELECT COUNT(*) FROM Orders WHERE CustomerID = ?", (id,))
            if cursor.fetchone()[0] > 0:
                flash("Cannot delete customer with existing orders.", "danger")
            else:
                cursor.execute("DELETE FROM Customers WHERE ID = ?", (id,))
                flash("Customer deleted successfully.", "success")
    except Exception as e:
        flash(f"Database error during deletion: {str(e)}", "danger")

    return redirect(url_for('customers'))

# ----------------------------------------------------------------------
# Products Management
# ----------------------------------------------------------------------

@app.route('/products')
def products():
    if 'username' not in session:
        return redirect(url_for('login'))

    with db_cursor() as cursor:
        cursor.execute("SELECT * FROM Products")
        products = cursor.fetchall()
        
    return render_template('products.html', products=products)

@app.route('/add_product', methods=['GET', 'POST'])
def add_product():
    if 'username' not in session:
        return redirect(url_for('login'))

    if request.method == 'POST':
        name = request.form['name']
        price = float(request.form['price'])
        stock = int(request.form['stock'])

        try:
            with db_cursor() as cursor:
                cursor.execute("INSERT INTO Products (Name, Price, Stock) VALUES (?, ?, ?)", (name, price, stock))
            flash("Product added successfully.", 'success')
            return redirect(url_for('products'))
        except Exception as e:
            flash(f"Error adding product: {str(e)}", "danger")
            return redirect(url_for('add_product'))

    return render_template('add_product.html')

@app.route('/products/update/<int:product_id>', methods=['GET', 'POST'])
def update_product(product_id):
    if 'username' not in session:
        return redirect(url_for('login'))

    if request.method == 'POST':
        name = request.form['name']
        price = float(request.form['price'])
        stock = int(request.form['stock'])

        try:
            with db_cursor() as cursor:
                cursor.execute("UPDATE Products SET Name = ?, Price = ?, Stock = ? WHERE ID = ?", (name, price, stock, product_id))
            flash("Product updated successfully.", 'success')
            return redirect(url_for('products'))
        except Exception as e:
            flash(f"Error updating product: {str(e)}", "danger")
            return redirect(url_for('update_product', product_id=product_id))

    # GET request logic
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM Products WHERE ID = ?", (product_id,))
    product = cursor.fetchone()
    conn.close()
    
    return render_template('update_product.html', product=product)

@app.route('/delete_product/<int:product_id>')
def delete_product(product_id):
    if 'username' not in session:
        return redirect(url_for('login'))

    try:
        with db_cursor() as cursor:
            cursor.execute("SELECT COUNT(*) FROM Orders WHERE ProductID = ?", (product_id,))
            if cursor.fetchone()[0] > 0:
                flash("Cannot delete product with existing orders.", "danger")
            else:
                cursor.execute("DELETE FROM Products WHERE ID = ?", (product_id,))
                flash("Product deleted successfully.", "success")
    except Exception as e:
        flash(f"Database error during deletion: {str(e)}", "danger")

    return redirect(url_for('products'))

# ----------------------------------------------------------------------
# Orders Management
# ----------------------------------------------------------------------

@app.route('/orders')
def orders():
    if 'username' not in session:
        return redirect(url_for('login'))

    with db_cursor() as cursor:
        cursor.execute("""
            SELECT Orders.ID, Customers.Name as CustomerName, Products.Name as ProductName, Orders.Quantity
            FROM Orders
            JOIN Customers ON Orders.CustomerID = Customers.ID
            JOIN Products ON Orders.ProductID = Products.ID
        """)
        orders = cursor.fetchall()
        
    return render_template('orders.html', orders=orders)

@app.route('/add_order', methods=['GET', 'POST'])
def add_order():
    if 'username' not in session:
        return redirect(url_for('login'))

    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT ID, Name FROM Customers")
    customers = cursor.fetchall()
    cursor.execute("SELECT ID, Name, Price, Stock FROM Products")
    products = cursor.fetchall()
    conn.close()

    if request.method == 'POST':
        customer_id = request.form['customer_id']
        product_id = request.form['product_id']
        quantity = int(request.form['quantity'])

        try:
            with db_cursor() as cursor:
                cursor.execute("INSERT INTO Orders (CustomerID, ProductID, Quantity) VALUES (?, ?, ?)", (customer_id, product_id, quantity))
            flash("Order added successfully.", 'success')
            return redirect(url_for('orders'))
        except Exception as e:
            flash(f"Error adding order: {str(e)}", "danger")
            return redirect(url_for('add_order'))

    return render_template('add_order.html', customers=customers, products=products)

@app.route('/orders/update/<int:order_id>', methods=['GET', 'POST'])
def update_order(order_id):
    if 'username' not in session:
        return redirect(url_for('login'))

    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT ID, Name FROM Customers")
    customers = cursor.fetchall()
    cursor.execute("SELECT ID, Name FROM Products")
    products = cursor.fetchall()
    
    # Get current order data for GET request and form submission
    cursor.execute("SELECT * FROM Orders WHERE ID = ?", (order_id,))
    order = cursor.fetchone()
    conn.close()

    if request.method == 'POST':
        customer_id = int(request.form['customer_id'])
        product_id = int(request.form['product_id'])
        quantity = int(request.form['quantity'])

        try:
            with db_cursor() as cursor:
                cursor.execute("UPDATE Orders SET CustomerID = ?, ProductID = ?, Quantity = ? WHERE ID = ?", 
                                 (customer_id, product_id, quantity, order_id))
            flash("Order updated successfully.", 'success')
            return redirect(url_for('orders'))
        except Exception as e:
            flash(f"Error updating order: {str(e)}", "danger")
            return redirect(url_for('update_order', order_id=order_id))

    return render_template('update_order.html', order=order, customers=customers, products=products)

@app.route('/delete_order/<int:order_id>')
def delete_order(order_id):
    if 'username' not in session:
        return redirect(url_for('login'))

    try:
        with db_cursor() as cursor:
            cursor.execute("DELETE FROM Orders WHERE ID = ?", (order_id,))
            flash("Order deleted successfully.", "success")
    except Exception as e:
        flash(f"Error deleting order: {str(e)}", "danger")
        
    return redirect('/orders')

# ----------------------------------------------------------------------
# Application Runner
# ----------------------------------------------------------------------

if __name__ == '__main__':
    app.run(debug=True)