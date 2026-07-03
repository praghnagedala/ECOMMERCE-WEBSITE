import sqlite3

conn = sqlite3.connect("database.db")

cursor = conn.cursor()

products = [
("Wireless Headphones","Bluetooth Headphones",2999,"https://via.placeholder.com/250","Electronics"),
("Smart Watch","Fitness Smart Watch",4999,"https://via.placeholder.com/250","Electronics"),
("Gaming Mouse","RGB Gaming Mouse",1499,"https://via.placeholder.com/250","Accessories"),
("Laptop Backpack","Waterproof Backpack",1999,"https://via.placeholder.com/250","Bags"),
("Sports Shoes","Running Shoes",3499,"https://via.placeholder.com/250","Footwear"),
("T-Shirt","Cotton T-Shirt",799,"https://via.placeholder.com/250","Clothing")
]

cursor.executemany("""
INSERT INTO products(name,description,price,image,category)
VALUES(?,?,?,?,?)
""", products)

conn.commit()

conn.close()

print("Products Added Successfully")