import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import sqlite3
from datetime import datetime, timedelta
import csv
import os
import shutil

DB_FILE = "general_store.db"

# ---------------- DATABASE ----------------
class DB:
    def __init__(self):
        self.conn = sqlite3.connect(DB_FILE)
        self.conn.row_factory = sqlite3.Row
        self.create_tables()

    def create_tables(self):
        c = self.conn.cursor()

        c.execute("""
        CREATE TABLE IF NOT EXISTS products(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            product_code TEXT,
            name TEXT,
            purchase_price REAL,
            sale_price REAL,
            quantity INTEGER,
            company TEXT
        )
        """)

        c.execute("""
        CREATE TABLE IF NOT EXISTS sales(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            product_code TEXT,
            name TEXT,
            sale_price REAL,
            quantity INTEGER,
            customer TEXT,
            sale_date TEXT
        )
        """)

        self.conn.commit()

    # ---------- PRODUCTS ----------
    def add_product(self, code, name, pp, sp, qty, company):
        self.conn.execute(
            "INSERT INTO products VALUES(NULL,?,?,?,?,?,?)",
            (code, name, pp, sp, qty, company)
        )
        self.conn.commit()

    def get_products(self):
        return self.conn.execute("SELECT * FROM products").fetchall()

    def find_product(self, key):
        return self.conn.execute(
            "SELECT * FROM products WHERE product_code=? OR name=?",
            (key, key)
        ).fetchone()

    def update_stock(self, pid, new_qty):
        self.conn.execute(
            "UPDATE products SET quantity=? WHERE id=?",
            (new_qty, pid)
        )
        self.conn.commit()

    # ---------- SALES ----------
    def add_sale(self, code, name, price, qty, customer):
        date = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self.conn.execute(
            "INSERT INTO sales VALUES(NULL,?,?,?,?,?,?)",
            (code, name, price, qty, customer, date)
        )
        self.conn.commit()

    def get_sales(self):
        return self.conn.execute("SELECT * FROM sales").fetchall()

# ---------------- APP ----------------
class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("General Store Management System")
        self.geometry("900x600")
        self.db = DB()
        self.cart = []

        self.build_ui()
        self.load_products()

    def build_ui(self):
        tabs = ttk.Notebook(self)
        tabs.pack(fill="both", expand=True)

        self.tab_products = ttk.Frame(tabs)
        self.tab_sales = ttk.Frame(tabs)
        self.tab_reports = ttk.Frame(tabs)

        tabs.add(self.tab_products, text="Products")
        tabs.add(self.tab_sales, text="Sales")
        tabs.add(self.tab_reports, text="Reports")

        self.build_products_tab()
        self.build_sales_tab()
        self.build_reports_tab()

    # ---------- PRODUCTS TAB ----------
    def build_products_tab(self):
        frm = ttk.Frame(self.tab_products, padding=10)
        frm.pack(fill="x")

        labels = ["Code", "Name", "Buy Price", "Sell Price", "Qty", "Company"]
        self.prod_vars = {}

        for i, l in enumerate(labels):
            ttk.Label(frm, text=l).grid(row=0, column=i)
            v = tk.StringVar()
            self.prod_vars[l] = v
            ttk.Entry(frm, textvariable=v, width=12).grid(row=1, column=i)

        ttk.Button(frm, text="Add Product", command=self.add_product).grid(row=1, column=6, padx=10)

        self.prod_tree = ttk.Treeview(self.tab_products,
            columns=("id","code","name","pp","sp","qty","company"),
            show="headings", height=15)

        for c in self.prod_tree["columns"]:
            self.prod_tree.heading(c, text=c.upper())

        self.prod_tree.pack(fill="both", expand=True, pady=10)

    def add_product(self):
        try:
            v = self.prod_vars
            self.db.add_product(
                v["Code"].get(),
                v["Name"].get(),
                float(v["Buy Price"].get()),
                float(v["Sell Price"].get()),
                int(v["Qty"].get()),
                v["Company"].get()
            )
            messagebox.showinfo("Success", "Product added")
            self.load_products()
        except Exception as e:
            messagebox.showerror("Error", str(e))

    def load_products(self):
        for i in self.prod_tree.get_children():
            self.prod_tree.delete(i)

        for p in self.db.get_products():
            self.prod_tree.insert("", "end", values=(
                p["id"], p["product_code"], p["name"],
                p["purchase_price"], p["sale_price"],
                p["quantity"], p["company"]
            ))

    # ---------- SALES TAB ----------
    def build_sales_tab(self):
        frm = ttk.Frame(self.tab_sales, padding=10)
        frm.pack(fill="x")

        self.sale_code = tk.StringVar()
        self.sale_qty = tk.StringVar(value="1")
        self.sale_customer = tk.StringVar()

        ttk.Label(frm, text="Product Code/Name").grid(row=0, column=0)
        ttk.Entry(frm, textvariable=self.sale_code).grid(row=0, column=1)

        ttk.Label(frm, text="Quantity").grid(row=0, column=2)
        ttk.Entry(frm, textvariable=self.sale_qty, width=6).grid(row=0, column=3)

        ttk.Label(frm, text="Customer").grid(row=0, column=4)
        ttk.Entry(frm, textvariable=self.sale_customer).grid(row=0, column=5)

        ttk.Button(frm, text="Sell", command=self.sell_product).grid(row=0, column=6, padx=10)

    def sell_product(self):
        try:
            prod = self.db.find_product(self.sale_code.get())
            if not prod:
                raise Exception("Product not found")

            qty = int(self.sale_qty.get())
            if prod["quantity"] < qty:
                raise Exception("Not enough stock")

            self.db.update_stock(prod["id"], prod["quantity"] - qty)
            self.db.add_sale(
                prod["product_code"],
                prod["name"],
                prod["sale_price"],
                qty,
                self.sale_customer.get() or "Walk-in"
            )

            messagebox.showinfo("Success", "Sale recorded")
            self.load_products()
        except Exception as e:
            messagebox.showerror("Error", str(e))

    # ---------- REPORTS ----------
    def build_reports_tab(self):
        ttk.Button(self.tab_reports, text="Export Sales CSV", command=self.export_csv).pack(pady=20)

    def export_csv(self):
        path = filedialog.asksaveasfilename(defaultextension=".csv")
        if not path:
            return

        rows = self.db.get_sales()
        with open(path, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["ID","Code","Name","Price","Qty","Customer","Date"])
            for r in rows:
                w.writerow(r)

        messagebox.showinfo("Exported", "CSV exported successfully")

# ---------------- RUN ----------------
if __name__ == "__main__":
    app = App()
    app.mainloop()
