from flask import Flask, render_template, request, redirect, session, url_for
from pymongo import MongoClient
from datetime import datetime
from bson.objectid import ObjectId
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from openpyxl import Workbook

app = Flask(__name__)
app.secret_key = "starcare_secret"

# MongoDB
client = MongoClient("mongodb://localhost:27017/")
db = client["hospital_expenses"]
expenses_collection = db["expenses"]


# 🔐 حماية الصفحات
def login_required():
    if "admin" not in session:
        return False
    return True


# ---------------- DASHBOARD ----------------
@app.route("/")
def dashboard():

    if not login_required():
        return redirect("/login")

    total_expenses = list(expenses_collection.find())

    total_amount = sum(item.get("amount", 0) for item in total_expenses)

    paid = expenses_collection.count_documents({"status": "Paid"})
    pending = expenses_collection.count_documents({"status": "Pending"})
    transfer = expenses_collection.count_documents({"status": "Transfer"})
    overdue = expenses_collection.count_documents({"status": "Pending"})

    return render_template(
        "dashboard.html",
        total_amount=total_amount,
        paid=paid,
        pending=pending,
        transfer=transfer,
        overdue=overdue
    )


# ---------------- ADD EXPENSE ----------------
@app.route("/add", methods=["GET", "POST"])
def add_expense():

    if not login_required():
        return redirect("/login")

    if request.method == "POST":

        try:
            amount_value = float(request.form.get("amount", 0))
        except:
            amount_value = 0

        data = {
            "department": request.form.get("department"),
            "vendor": request.form.get("vendor"),
            "description": request.form.get("description"),
            "amount": amount_value,
            "status": request.form.get("status"),
            "date": datetime.now()
        }

        expenses_collection.insert_one(data)

        return redirect("/expenses")

    return render_template("add_expense.html")


# ---------------- LOGIN ----------------
@app.route("/login", methods=["GET", "POST"])
def login():

    # إذا مسجل دخول، يروح داشبورد
    if "admin" in session:
        return redirect("/")

    if request.method == "POST":

        username = request.form.get("username")
        password = request.form.get("password")

        if username == "admin" and password == "1234":

            session["admin"] = True
            return redirect("/")

        return render_template("login.html", error="Invalid credentials")

    return render_template("login.html")


# ---------------- LOGOUT ----------------
@app.route("/logout")
def logout():

    session.pop("admin", None)
    return redirect("/login")


# ---------------- EXPENSES LIST ----------------
@app.route("/expenses")
def expenses():

    if not login_required():
        return redirect("/login")

    search = request.args.get("search")

    if search:
        data = list(expenses_collection.find({
            "vendor": {
                "$regex": search,
                "$options": "i"
            }
        }))
    else:
        data = list(expenses_collection.find())

    return render_template(
        "expenses.html",
        expenses=data
    )

@app.route("/edit/<id>", methods=["GET", "POST"])
def edit_expense(id):

    if "admin" not in session:
        return redirect("/login")

    expense = expenses_collection.find_one({"_id": ObjectId(id)})

    if request.method == "POST":

        expenses_collection.update_one(
            {"_id": ObjectId(id)},
            {"$set": {
                "department": request.form["department"],
                "vendor": request.form["vendor"],
                "description": request.form["description"],
                "amount": float(request.form["amount"]),
                "status": request.form["status"]
            }}
        )

        return redirect("/expenses")

    return render_template("edit_expense.html", expense=expense)

@app.route("/download_pdf")
def download_pdf():

    if "admin" not in session:
        return redirect("/login")

    data = list(expenses_collection.find())

    file_path = "expenses_report.pdf"
    pdf = SimpleDocTemplate(file_path, pagesize=A4)

    table_data = [["Department", "Vendor", "Amount", "Status"]]

    for item in data:
        table_data.append([
            item.get("department"),
            item.get("vendor"),
            str(item.get("amount")),
            item.get("status")
        ])

    table = Table(table_data)

    table.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.grey),
        ('TEXTCOLOR', (0,0), (-1,0), colors.white),
        ('GRID', (0,0), (-1,-1), 0.5, colors.black),
        ('BACKGROUND', (0,1), (-1,-1), colors.whitesmoke),
    ]))

    pdf.build([table])

    return redirect("/expenses")

@app.route("/download_excel")
def download_excel():

    if "admin" not in session:
        return redirect("/login")

    data = list(expenses_collection.find())

    wb = Workbook()
    ws = wb.active
    ws.title = "Expenses"

    ws.append(["Department", "Vendor", "Amount", "Status"])

    for item in data:
        ws.append([
            item.get("department"),
            item.get("vendor"),
            item.get("amount"),
            item.get("status")
        ])

    file_path = "expenses.xlsx"
    wb.save(file_path)

    return redirect("/expenses")

# ---------------- DELETE ----------------
@app.route("/delete/<id>")
def delete(id):

    if not login_required():
        return redirect("/login")

    expenses_collection.delete_one({"_id": ObjectId(id)})

    return redirect("/expenses")


# ---------------- RUN ----------------
if __name__ == "__main__":
    app.run()