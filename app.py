from flask import Flask, render_template, request, redirect, url_for, flash, send_file
from flask_mysqldb import MySQL
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash
import pandas as pd
import config

app = Flask(__name__)
app.config.from_object(config)

mysql = MySQL(app)

login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = "login"

class User(UserMixin):
    def __init__(self, id, username, password):
        self.id = id
        self.username = username
        self.password = password

@login_manager.user_loader
def load_user(user_id):
    cur = mysql.connection.cursor()
    cur.execute("SELECT * FROM users WHERE id=%s", (user_id,))
    user = cur.fetchone()
    if user:
        return User(user[0], user[1], user[2])
    return None

@app.route("/")
def home():
    return render_template("home.html")
@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username")
        password = generate_password_hash(request.form.get("password"))

        cur = mysql.connection.cursor()

        # Check if user already exists
        cur.execute("SELECT * FROM users WHERE username=%s", (username,))
        existing_user = cur.fetchone()

        if existing_user:
            flash("User already registered. Please login instead.", "danger")
            return redirect(url_for("register"))

        # Insert new user
        cur.execute(
            "INSERT INTO users(username, password) VALUES(%s, %s)",
            (username, password)
        )
        mysql.connection.commit()
        cur.close()

        flash("Registration successful. Please login.", "success")
        return redirect(url_for("login"))

    return render_template("register.html")
@app.route("/login", methods=["GET","POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username")
        password = request.form.get("password")

        cur = mysql.connection.cursor()
        cur.execute("SELECT * FROM users WHERE username=%s", (username,))
        user = cur.fetchone()

        if user and check_password_hash(user[2], password):
            login_user(User(user[0], user[1], user[2]))
            flash("Login successful", "success")
            return redirect(url_for("dashboard"))
        else:
            flash("Invalid credentials", "danger")

    return render_template("login.html")

@app.route("/dashboard")
@login_required
def dashboard():
    cur = mysql.connection.cursor()
    cur.execute("SELECT COUNT(*) FROM vendors")
    total = cur.fetchone()[0]
    return render_template("dashboard.html", total=total)
    

@app.route("/add_vendor", methods=["GET", "POST"])
@login_required
def add_vendor():
    
    print("ADD_VENDOR ROUTE HIT")
    if request.method == "POST":
        print("ADD VENDOR ROUTE HIT")

        name = request.form["name"]
        company = request.form["company"]
        category = request.form["category"]
        email = request.form["email"]
        phone = request.form["phone"]

        cur = mysql.connection.cursor()
        cur.execute("INSERT INTO vendors(name, company, category, email, phone) VALUES(%s,%s,%s,%s,%s)",
            (name, company, category, email, phone))
        mysql.connection.commit()
        

        flash("Vendor added successfully")
        return redirect(url_for("vendors"))

    return render_template("add_vendor.html")

@app.route("/vendors")
@login_required
def vendors():
    search = request.args.get("search","")
    page = int(request.args.get("page",1))
    limit = 5
    offset = (page-1)*limit

    cur = mysql.connection.cursor()
    cur.execute("SELECT * FROM vendors WHERE name LIKE %s LIMIT %s OFFSET %s",
                (f"%{search}%",limit,offset))
    data = cur.fetchall()

    cur.execute("SELECT COUNT(*) FROM vendors WHERE name LIKE %s",
                (f"%{search}%",))
    total = cur.fetchone()[0]
    pages = (total//limit)+1

    return render_template("vendors.html", vendors=data, pages=pages, search=search)

@app.route("/edit_vendor/<int:id>", methods=["GET","POST"])
@login_required
def edit_vendor(id):
    cur = mysql.connection.cursor()

    if request.method == "POST":
        name = request.form["name"]
        company = request.form["company"]
        category = request.form["category"]
        email = request.form["email"]
        phone = request.form["phone"]

        cur.execute("""
            UPDATE vendors 
            SET name=%s, company=%s, category=%s, email=%s, phone=%s 
            WHERE id=%s
        """, (name, company, category, email, phone, id))
        mysql.connection.commit()


        flash("Vendor updated")
        return redirect(url_for("vendors"))

    cur.execute("SELECT * FROM vendors WHERE id=%s",(id,))
    vendor = cur.fetchone()
    return render_template("add_vendor.html", vendor=vendor)

@app.route("/delete_vendor/<int:id>")
def delete_vendor(id):
    cur = mysql.connection.cursor()

    # Step 1: Delete related transactions
    cur.execute("DELETE FROM transactions WHERE vendor_id=%s", (id,))

    # Step 2: Delete vendor
    cur.execute("DELETE FROM vendors WHERE id=%s", (id,))

    mysql.connection.commit()

    flash("Vendor deleted successfully", "success")
    return redirect(url_for("vendors"))

@app.route("/export")
@login_required
def export():
    cur = mysql.connection.cursor()
    cur.execute("SELECT * FROM vendors")
    data = cur.fetchall()

    df = pd.DataFrame(data, columns=[
    "ID",
    "Name",
    "Email",
    "Phone",
    "Company",
    "Category",
    "Created"
])
    file = "vendors.xlsx"
    df.to_excel(file,index=False)
    return send_file(file, as_attachment=True)

@app.route("/logout")
@login_required
def logout():
    logout_user()
    return redirect(url_for("home"))

@app.route("/vendor_action/<int:vendor_id>")
def vendor_action(vendor_id):
    cur = mysql.connection.cursor()
    cur.execute("SELECT * FROM vendors WHERE id=%s", (vendor_id,))
    vendor = cur.fetchone()

    category = vendor[3]  # category column

    if category == "Supplier":
        return redirect(url_for("add_product", vendor_id=vendor_id))

    elif category == "Distributor":
        return redirect(url_for("distributor_task", vendor_id=vendor_id))

    elif category == "Contractor":
        return redirect(url_for("contractor_task", vendor_id=vendor_id))

    else:
        return redirect(url_for("other_task", vendor_id=vendor_id))

@app.route("/add_product/<int:vendor_id>", methods=["GET", "POST"])
def add_product(vendor_id):
    cur = mysql.connection.cursor()

    # Get vendor details
    cur.execute("SELECT * FROM vendors WHERE id=%s", (vendor_id,))
    vendor = cur.fetchone()

    if request.method == "POST":
        product_name = request.form.get("product_name")
        price = request.form.get("price")

        cur.execute(
            "INSERT INTO products(vendor_id, product_name, price) VALUES(%s,%s,%s)",
            (vendor_id, product_name, price)
        )
        mysql.connection.commit()

        flash("Product added successfully", "success")
        return redirect(url_for("vendors"))

    return render_template("add_product.html", vendor=vendor)


@app.route("/generate_bill/<int:vendor_id>", methods=["GET", "POST"])
def generate_bill(vendor_id):
    cur = mysql.connection.cursor()

    # Fetch products of that vendor
    cur.execute("SELECT * FROM products WHERE vendor_id=%s", (vendor_id,))
    products = cur.fetchall()

    if request.method == "POST":
        product_id = request.form.get("product_id")
        quantity = int(request.form.get("quantity"))

        # Get price
        cur.execute("SELECT price FROM products WHERE id=%s", (product_id,))
        price = cur.fetchone()[0]

        total_amount = price * quantity

        cur.execute(
            "INSERT INTO transactions(vendor_id, product_id, quantity, total_amount) VALUES(%s,%s,%s,%s)",
            (vendor_id, product_id, quantity, total_amount)
        )
        mysql.connection.commit()

        flash("Bill generated successfully", "success")
        return redirect(url_for("vendors"))

    return render_template("generate_bill.html", products=products)

@app.route("/transactions/<int:vendor_id>")
def view_transactions(vendor_id):
    cur = mysql.connection.cursor()

    cur.execute("""
        SELECT t.id, p.product_name, t.quantity, t.total_amount, t.transaction_date
        FROM transactions t
        JOIN products p ON t.product_id = p.id
        WHERE t.vendor_id=%s
    """, (vendor_id,))

    transactions = cur.fetchall()

    return render_template("transactions.html", transactions=transactions)

@app.route("/distributor_task/<int:vendor_id>", methods=["GET","POST"])
def distributor_task(vendor_id):
    cur = mysql.connection.cursor()

    if request.method == "POST":
        product_name = request.form.get("product_name")
        quantity = request.form.get("quantity")

        cur.execute(
            "INSERT INTO transactions(vendor_id, product_id, quantity, total_amount) VALUES(%s, NULL, %s, 0)",
            (vendor_id, quantity)
        )
        mysql.connection.commit()

        flash("Distribution recorded", "success")
        return redirect(url_for("vendors"))

    return render_template("distributor.html")

@app.route("/contractor_task/<int:vendor_id>", methods=["GET","POST"])
def contractor_task(vendor_id):
    cur = mysql.connection.cursor()

    if request.method == "POST":
        service_name = request.form.get("service_name")
        amount = request.form.get("amount")

        cur.execute(
            "INSERT INTO transactions(vendor_id, product_id, quantity, total_amount) VALUES(%s, NULL, 1, %s)",
            (vendor_id, amount)
        )
        mysql.connection.commit()

        flash("Service bill generated", "success")
        return redirect(url_for("vendors"))

    return render_template("contractor.html")

@app.route("/other_task/<int:vendor_id>", methods=["GET","POST"])
def other_task(vendor_id):
    cur = mysql.connection.cursor()

    if request.method == "POST":
        note = request.form.get("note")

        cur.execute(
            "INSERT INTO transactions(vendor_id, product_id, quantity, total_amount) VALUES(%s, NULL, 0, 0)",
            (vendor_id,)
        )
        mysql.connection.commit()

        flash("General transaction added", "success")
        return redirect(url_for("vendors"))

    return render_template("other.html")

if __name__ == "__main__":
    app.run(debug=True)