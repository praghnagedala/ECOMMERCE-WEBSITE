import smtplib
from email.mime.text import MIMEText
import os
from werkzeug.utils import secure_filename
from flask import Flask, render_template, request, redirect, url_for, flash, session
import sqlite3

app = Flask(__name__)
UPLOAD_FOLDER = "static/images"
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
app.secret_key = "mysecretkey"

# ---------- Database Connection ----------
def get_db_connection():
    conn = sqlite3.connect("database.db")
    conn.row_factory = sqlite3.Row
    return conn
def send_order_email(receiver_email, customer_name, total):

    sender_email = "your_email@gmail.com"
    sender_password = "your_app_password"

    subject = "Order Confirmation"

    body = f"""
Hello {customer_name},

Your order has been placed successfully.

Total Amount: ₹{total}

Thank you for shopping with ShopEase!

"""

    message = MIMEText(body)

    message["Subject"] = subject
    message["From"] = sender_email
    message["To"] = receiver_email

    server = smtplib.SMTP("smtp.gmail.com", 587)

    server.starttls()

    server.login(sender_email, sender_password)

    server.sendmail(
        sender_email,
        receiver_email,
        message.as_string()
    )

    server.quit()

# ---------- Create Users Table ----------
def create_table():
    conn = get_db_connection()

    # Users Table
    conn.execute("""
    CREATE TABLE IF NOT EXISTS users(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        email TEXT UNIQUE NOT NULL,
        password TEXT NOT NULL
    )
    """)

    # Products Table
    conn.execute("""
    CREATE TABLE IF NOT EXISTS products(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        description TEXT,
        price INTEGER NOT NULL,
        image TEXT,
        category TEXT
    )
    """)
    # Cart Table
    conn.execute("""
    CREATE TABLE IF NOT EXISTS cart(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        product_id INTEGER NOT NULL,
        quantity INTEGER DEFAULT 1,
        FOREIGN KEY(user_id) REFERENCES users(id),
        FOREIGN KEY(product_id) REFERENCES products(id)
    )
    """)
    # Orders Table
    conn.execute("""
    CREATE TABLE IF NOT EXISTS orders(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        customer_name TEXT NOT NULL,
        phone TEXT NOT NULL,
        address TEXT NOT NULL,
        payment_method TEXT NOT NULL,
        total INTEGER NOT NULL,
        order_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)
    conn.execute("""
    CREATE TABLE IF NOT EXISTS admin(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        password TEXT NOT NULL
    )
    """)
    conn.execute("""
    INSERT OR IGNORE INTO admin(username,password)
    VALUES(?,?)
    """, ("admin", "admin123"))
    conn.execute("""
    CREATE TABLE IF NOT EXISTS reviews(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        product_id INTEGER,
        rating INTEGER,
        review TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(user_id) REFERENCES users(id),
        FOREIGN KEY(product_id) REFERENCES products(id)
    )
    """)

    conn.commit()
    conn.close()

create_table()

# ---------- Home ----------
@app.route("/")
def home():

    search = request.args.get("search")
    category = request.args.get("category")

    conn = get_db_connection()

    query = "SELECT * FROM products WHERE 1=1"
    params = []

    if search:
        query += " AND name LIKE ?"
        params.append(f"%{search}%")

    if category:
        query += " AND category = ?"
        params.append(category)

    products = conn.execute(query, params).fetchall()

    # Get all distinct categories
    categories = conn.execute(
        "SELECT DISTINCT category FROM products"
    ).fetchall()

    conn.close()

    return render_template(
        "index.html",
        products=products,
        categories=categories,
        search=search,
        category=category
    )
@app.route("/product/<int:id>")
def product_details(id):

    conn = get_db_connection()

    product = conn.execute(
        "SELECT * FROM products WHERE id=?",
        (id,)
    ).fetchone()

    conn.close()

    if product is None:
        return "Product Not Found"

    return render_template("product.html", product=product)
@app.route("/add_to_cart/<int:product_id>")
def add_to_cart(product_id):

    if "user_id" not in session:
        flash("Please login first.")
        return redirect(url_for("login"))

    conn = get_db_connection()

    existing = conn.execute(
        "SELECT * FROM cart WHERE user_id=? AND product_id=?",
        (session["user_id"], product_id)
    ).fetchone()

    if existing:
        conn.execute(
            "UPDATE cart SET quantity = quantity + 1 WHERE id=?",
            (existing["id"],)
        )
    else:
        conn.execute(
            "INSERT INTO cart(user_id, product_id, quantity) VALUES(?,?,1)",
            (session["user_id"], product_id)
        )

    conn.commit()
    conn.close()

    flash("Product added to cart!")

    return redirect(url_for("home"))
# ---------- Register ----------
@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form["name"]
        email = request.form["email"]
        password = request.form["password"]

        conn = get_db_connection()

        try:
            conn.execute(
                "INSERT INTO users(name,email,password) VALUES(?,?,?)",
                (name, email, password)
            )
            conn.commit()
            flash("Registration Successful!")
            return redirect(url_for("login"))

        except:
            flash("Email already exists!")

        finally:
            conn.close()

    return render_template("register.html")

# ---------- Login ----------
@app.route("/login", methods=["GET","POST"])
def login():

    if request.method=="POST":

        email=request.form["email"]
        password=request.form["password"]

        conn=get_db_connection()

        user=conn.execute(
            "SELECT * FROM users WHERE email=? AND password=?",
            (email,password)
        ).fetchone()

        conn.close()

        if user:
            session["user"] = user["name"]
            session["user_id"] = user["id"]
            return redirect(url_for("home"))

        flash("Invalid Email or Password")

    return render_template("login.html")

# ---------- Logout ----------
@app.route("/logout")
def logout():
    session.clear()
    return redirect("/")
@app.route("/cart")
def cart():

    if "user_id" not in session:
        flash("Please login first.")
        return redirect(url_for("login"))

    conn = get_db_connection()

    cart_items = conn.execute("""
        SELECT
            cart.id,
            cart.quantity,
            products.id AS product_id,
            products.name,
            products.price,
            products.image
        FROM cart
        JOIN products
        ON cart.product_id = products.id
        WHERE cart.user_id = ?
    """, (session["user_id"],)).fetchall()

    total = 0

    for item in cart_items:
        total += item["price"] * item["quantity"]

    conn.close()

    return render_template(
        "cart.html",
        cart_items=cart_items,
        total=total
    )
@app.route("/increase/<int:cart_id>")
def increase(cart_id):

    if "user_id" not in session:
        return redirect(url_for("login"))

    conn = get_db_connection()

    conn.execute(
        "UPDATE cart SET quantity = quantity + 1 WHERE id=?",
        (cart_id,)
    )

    conn.commit()
    conn.close()

    return redirect(url_for("cart"))
@app.route("/decrease/<int:cart_id>")
def decrease(cart_id):

    if "user_id" not in session:
        return redirect(url_for("login"))

    conn = get_db_connection()

    item = conn.execute(
        "SELECT quantity FROM cart WHERE id=?",
        (cart_id,)
    ).fetchone()

    if item["quantity"] > 1:

        conn.execute(
            "UPDATE cart SET quantity = quantity - 1 WHERE id=?",
            (cart_id,)
        )

    conn.commit()
    conn.close()

    return redirect(url_for("cart"))
@app.route("/remove/<int:cart_id>")
def remove(cart_id):

    if "user_id" not in session:
        return redirect(url_for("login"))

    conn = get_db_connection()

    conn.execute(
        "DELETE FROM cart WHERE id=? AND user_id=?",
        (cart_id, session["user_id"])
    )

    conn.commit()
    conn.close()

    flash("Item removed from cart!")

    return redirect(url_for("cart"))
@app.route("/checkout", methods=["GET", "POST"])
def checkout():

    if "user_id" not in session:
        flash("Please login first.")
        return redirect(url_for("login"))

    conn = get_db_connection()

    cart_items = conn.execute("""
        SELECT
            products.name,
            products.price,
            cart.quantity
        FROM cart
        JOIN products
        ON cart.product_id = products.id
        WHERE cart.user_id=?
    """,(session["user_id"],)).fetchall()

    total = 0

    for item in cart_items:
        total += item["price"] * item["quantity"]

    conn.close()

    if request.method == "POST":

        name = request.form["name"]
        phone = request.form["phone"]
        address = request.form["address"]

        session["customer_name"] = name
        session["phone"] = phone
        session["address"] = address
        session["total"] = total

        return redirect(url_for("payment"))

    return render_template(
        "checkout.html",
        cart_items=cart_items,
        total=total
    )
@app.route("/payment", methods=["GET","POST"])
def payment():

    if "user_id" not in session:
        return redirect(url_for("login"))

    if request.method == "POST":

        payment_method = request.form["payment"]

        session["payment_method"] = payment_method

        
        conn = get_db_connection()
        conn.execute("""
        INSERT INTO orders
        (user_id, customer_name, phone, address, payment_method, total)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (
            session["user_id"],
            session["customer_name"],
            session["phone"],
            session["address"],
            payment_method,
            session["total"]
        ))

        # Clear the cart after successful order
        conn.execute(
            "DELETE FROM cart WHERE user_id=?",
            (session["user_id"],)
        )

        conn.commit()
        conn.close()
        conn = get_db_connection()

        user = conn.execute(
            "SELECT email FROM users WHERE id=?",
            (session["user_id"],)
        ).fetchone()

        conn.close()
        send_order_email(
        user["email"],
        session["customer_name"],
        session["total"]
    )


        return redirect(url_for("success"))

    return render_template(
        "payment.html",
        total=session["total"]
    )



@app.route("/success")
def success():

    return render_template(
        "success.html",
        name=session["customer_name"],
        address=session["address"],
        phone=session["phone"],
        payment=session["payment_method"],
        total=session["total"]
    )
@app.route("/orders")
def orders():

    if "user_id" not in session:
        return redirect(url_for("login"))

    conn = get_db_connection()

    orders = conn.execute("""
        SELECT *
        FROM orders
        WHERE user_id=?
        ORDER BY order_date DESC
    """, (session["user_id"],)).fetchall()

    conn.close()

    return render_template(
        "orders.html",
        orders=orders
    )
@app.route("/admin")
def admin():

    if "admin" not in session:
        return redirect(url_for("admin_login"))

    conn = get_db_connection()

    products = conn.execute(
        "SELECT * FROM products"
    ).fetchall()

    conn.close()

    return render_template(
        "admin.html",
        products=products
    )
@app.route("/add_product", methods=["GET","POST"])
def add_product():

    if request.method == "POST":

        name = request.form["name"]
        description = request.form["description"]
        price = request.form["price"]
        category = request.form["category"]
        image_path = request.files["image"]

        filename = secure_filename(image_path.filename)

        image_path.save(
            os.path.join(
                app.config["UPLOAD_FOLDER"],
                filename
            )
        )

        image_path = "images/" + filename

        conn = get_db_connection()

        conn.execute("""
        INSERT INTO products
        (name,description,price,image,category)
        VALUES(?,?,?,?,?)
        """,
        (
            name,
            description,
            price,
            image,
            category
        ))

        conn.commit()
        conn.close()

        flash("Product Added Successfully!")

        return redirect(url_for("admin"))

    return render_template("add_product.html")
@app.route("/edit_product/<int:id>", methods=["GET", "POST"])
def edit_product(id):

    conn = get_db_connection()

    product = conn.execute(
        "SELECT * FROM products WHERE id=?",
        (id,)
    ).fetchone()

    if product is None:
        conn.close()
        return "Product Not Found"

    if request.method == "POST":

        name = request.form["name"]
        description = request.form["description"]
        price = request.form["price"]
        category = request.form["category"]
        image = request.form["image"]

        conn.execute("""
        UPDATE products
        SET
            name=?,
            description=?,
            price=?,
            image=?,
            category=?
        WHERE id=?
        """,
        (
            name,
            description,
            price,
            image,
            category,
            id
        ))

        conn.commit()
        conn.close()

        flash("Product Updated Successfully!")

        return redirect(url_for("admin"))

    conn.close()

    return render_template(
        "edit_product.html",
        product=product
    )
@app.route("/delete_product/<int:id>")
def delete_product(id):

    conn = get_db_connection()

    conn.execute(
        "DELETE FROM products WHERE id=?",
        (id,)
    )

    conn.commit()
    conn.close()

    flash("Product Deleted Successfully!")

    return redirect(url_for("admin"))
@app.route("/admin_login", methods=["GET", "POST"])
def admin_login():

    if request.method == "POST":

        username = request.form["username"]
        password = request.form["password"]

        conn = get_db_connection()

        admin = conn.execute(
            "SELECT * FROM admin WHERE username=? AND password=?",
            (username, password)
        ).fetchone()

        conn.close()

        if admin:

            session["admin"] = admin["username"]

            flash("Admin Login Successful!")

            return redirect(url_for("admin"))

        flash("Invalid Username or Password!")

    return render_template("admin_login.html")
@app.route("/admin_logout")
def admin_logout():

    session.pop("admin", None)

    flash("Admin Logged Out!")

    return redirect(url_for("admin_login"))
@app.route("/profile")
def profile():

    if "user" not in session:
        return redirect(url_for("login"))

    conn = get_db_connection()

    user = conn.execute(
        "SELECT * FROM users WHERE id=?",
        (session["user_id"],)
    ).fetchone()

    conn.close()

    return render_template(
    "product.html",
    product=product,
    reviews=reviews
)
@app.route("/review/<int:product_id>", methods=["POST"])
def review(product_id):

    if "user_id" not in session:
        flash("Please login first!")
        return redirect(url_for("login"))

    rating = request.form["rating"]
    review = request.form["review"]

    conn = get_db_connection()

    conn.execute("""
    INSERT INTO reviews(user_id, product_id, rating, review)
    VALUES (?, ?, ?, ?)
    """,
    (
        session["user_id"],
        product_id,
        rating,
        review
    ))
    reviews = conn.execute("""
    SELECT
    reviews.*,
    users.name
    FROM reviews
    JOIN users
    ON reviews.user_id = users.id
    WHERE product_id=?
    ORDER BY created_at DESC
    """,(id,)).fetchall()
    conn.execute("""
    CREATE TABLE IF NOT EXISTS wishlist(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        product_id INTEGER,
        FOREIGN KEY(user_id) REFERENCES users(id),
        FOREIGN KEY(product_id) REFERENCES products(id)
    )
    """)
    conn.commit()
    conn.close()

    flash("Review Added Successfully!")

    return redirect(url_for("product", id=product_id))
@app.route("/add_to_wishlist/<int:product_id>")
def add_to_wishlist(product_id):

    if "user_id" not in session:
        return redirect(url_for("login"))

    conn = get_db_connection()

    # Avoid duplicate wishlist entries
    existing = conn.execute("""
        SELECT * FROM wishlist
        WHERE user_id=? AND product_id=?
    """, (session["user_id"], product_id)).fetchone()

    if not existing:
        conn.execute("""
        INSERT INTO wishlist(user_id, product_id)
        VALUES(?,?)
        """, (session["user_id"], product_id))

        conn.commit()

    conn.close()

    return redirect(url_for("wishlist"))
@app.route("/wishlist")
def wishlist():

    if "user_id" not in session:
        return redirect(url_for("login"))

    conn = get_db_connection()

    items = conn.execute("""
        SELECT products.*
        FROM wishlist
        JOIN products
        ON wishlist.product_id = products.id
        WHERE wishlist.user_id=?
    """, (session["user_id"],)).fetchall()

    conn.close()

    return render_template("wishlist.html", items=items)
@app.route("/remove_wishlist/<int:product_id>")
def remove_wishlist(product_id):

    conn = get_db_connection()

    conn.execute("""
        DELETE FROM wishlist
        WHERE user_id=? AND product_id=?
    """, (session["user_id"], product_id))

    conn.commit()
    conn.close()

    return redirect(url_for("wishlist"))
if __name__ == "__main__":
    app.run(debug=True)