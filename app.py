from flask import Flask, render_template, request, redirect, url_for, send_from_directory
from flask_sqlalchemy import SQLAlchemy
from datetime import date
import os
import pandas as pd
import matplotlib.pyplot as plt
from io import BytesIO
import base64
import numpy as np
from datetime import datetime, timedelta

app = Flask(__name__)

# הגדרות בסיסיות למסד נתונים
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///mydb.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# תיקיית שמירה לקובצי CSV
app.config['UPLOAD_FOLDER'] = 'static/data'

db = SQLAlchemy(app)

# -------------------------
# MODELS
# -------------------------

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.Integer, unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password = db.Column(db.String(120), nullable=False)

    # קשר -> למשתמש יכולים להיות רכישות רבות
    purchases = db.relationship('Buy', backref='user', lazy=True)

    def __repr__(self):
        return f"<User {self.code} - {self.email}>"

class Buy(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    amount = db.Column(db.Float, nullable=False)
    price = db.Column(db.Float, nullable=False)
    category = db.Column(db.String(120), nullable=False)
    date = db.Column(db.Date, default=date.today)

    # קשר למשתמש
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)

    def __repr__(self):
        return f"<Buy {self.name} - {self.price}>"

# -------------------------
# ROUTES
# -------------------------

@app.route("/", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form["email"]
        password = request.form["password"]
        user = User.query.filter_by(email=email, password=password).first()
        if user:
            return redirect(url_for("profile", user_id=user.id))
        else:
            return render_template("login.html", error="User not found")
    return render_template("login.html")

@app.route("/profile/<int:user_id>", methods=["GET", "POST"])
def profile(user_id):
    user = User.query.get(user_id)
    if not user:
        return "User not found", 404

    # כל הרכישות האחרונות של המשתמש
    filtered_purchases = user.purchases

    # חישוב חלוקה לפי קטגוריות עבור גרף העוגה
    categories = [buy.category for buy in filtered_purchases]
    category_counts = pd.Series(categories).value_counts()

    # יצירת גרף עוגה עם matplotlib
    fig, ax = plt.subplots(figsize=(6, 6))  # הגדרת גודל הגרף כך שיתאים לדף
    ax.pie(category_counts, labels=category_counts.index, autopct='%1.1f%%', startangle=90)
    ax.axis('equal')  # לגרום לעוגה להיות מעגלית
    ax.set_title('Category Distribution')  # הוספת כותרת לגרף

    # שמירת הגרף כ-Base64 (במקום לשמור כקובץ תמונה פיזי)
    img = BytesIO()
    plt.savefig(img, format='png', bbox_inches='tight')  # משתמשים ב-bbox_inches כדי למנוע קיצוץ בתמונה
    img.seek(0)
    img_base64 = base64.b64encode(img.getvalue()).decode('utf8')

    # חישוב ההוצאות לפי ימים בשבוע עבור גרף העמודות
    days_of_week = ['Sunday', 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday']
    daily_expenses = {day: 0 for day in days_of_week}

    for purchase in filtered_purchases:
        day_of_week = purchase.date.strftime('%A')  # מקבל את היום בשבוע (לדוג' 'Monday')
        daily_expenses[day_of_week] += purchase.price  # מסכם את ההוצאות לפי יום

    # יצירת גרף עמודות של ההוצאות לפי ימים
    fig2, ax2 = plt.subplots(figsize=(6, 6))
    ax2.bar(daily_expenses.keys(), daily_expenses.values(), color='skyblue')

    # הוספת כותרת ותגיות לגרף העמודות
    ax2.set_title('Weekly Expenses by Day')
    ax2.set_xlabel('Day of the Week')
    ax2.set_ylabel('Total Expenses')

    # שמירת גרף העמודות כ-Base64
    img2 = BytesIO()
    plt.savefig(img2, format='png', bbox_inches='tight')
    img2.seek(0)
    img_base64_2 = base64.b64encode(img2.getvalue()).decode('utf8')

    return render_template('profile.html', user=user, filtered_purchases=filtered_purchases, 
                           img_base64=img_base64, img_base64_2=img_base64_2)

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        email = request.form["email"]
        password = request.form["password"]
        new_user = User(email=email, password=password, code=len(User.query.all()) + 1)
        db.session.add(new_user)
        db.session.commit()
        return redirect(url_for("login"))
    return render_template("register.html")

@app.route("/add/<int:user_id>", methods=["GET", "POST"])
def add(user_id):
    user = User.query.get(user_id)
    if not user:
        return "User not found", 404

    if request.method == "POST":
        name = request.form["name"]
        amount = float(request.form["amount"])
        price = float(request.form["price"])
        category = request.form["category"]
        buy_date = date.today()

        new_buy = Buy(name=name, amount=amount, price=price, category=category, date=buy_date, user_id=user.id)
        db.session.add(new_buy)
        db.session.commit()

        return redirect(url_for("profile", user_id=user.id))

    return render_template("add.html", user=user)

@app.route('/saveData/<int:user_id>', methods=["POST"])
def save_data(user_id):
    user = User.query.get(user_id)
    if not user:
        return "User not found", 404

    data = []
    for purchase in user.purchases:
        data.append({
            "Product": purchase.name,
            "Amount": purchase.amount,
            "Price": purchase.price,
            "Category": purchase.category,
            "Date": purchase.date
        })

    df = pd.DataFrame(data)
    file_path = os.path.join(app.config['UPLOAD_FOLDER'], f'user_{user_id}_data_backup.csv')

    if not os.path.exists(app.config['UPLOAD_FOLDER']):
        os.makedirs(app.config['UPLOAD_FOLDER'])

    df.to_csv(file_path, index=False)
    return redirect(url_for("backup_success", user_id=user.id))

@app.route('/backup_success/<int:user_id>')
def backup_success(user_id):
    return render_template("backup_success.html", user_id=user_id)

@app.route('/downloadData/<int:user_id>', methods=["GET"])
def download_data(user_id):
    file_path = os.path.join(app.config['UPLOAD_FOLDER'], f'user_{user_id}_data_backup.csv')
    return send_from_directory(app.config['UPLOAD_FOLDER'], f'user_{user_id}_data_backup.csv', as_attachment=True)

@app.route("/demoProfile", methods=["GET", "POST"])
def demoProfile():
    # יצירת נתונים דמויים בעזרת NumPy
    user_id = 1  # אנחנו מניחים שמשתמש לדוגמה עם ID 1
    codes = np.array([1, 2, 3, 4, 5])
    names = np.array(['Item A', 'Item B', 'Item C', 'Item D', 'Item E'])
    prices = np.array([100, 200, 150, 50, 300])
    amounts = np.array([1, 2, 1, 1, 1])
    categories = np.array(['Electronics', 'Clothing', 'Electronics', 'Food', 'Clothing'])
    dates = np.array([datetime.now() - timedelta(days=i) for i in range(5)])

    # יצירת DataFrame ב-Pandas
    data = {
        'Code': codes,
        'Name': names,
        'Price': prices,
        'Amount': amounts,
        'Category': categories,
        'Date': dates
    }

    df = pd.DataFrame(data)

    # סינון רכישות לפי תאריך אם יש חיפוש
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')

    if start_date:
        start_date = datetime.strptime(start_date, '%Y-%m-%d')
        df = df[df['Date'] >= start_date]

    if end_date:
        end_date = datetime.strptime(end_date, '%Y-%m-%d')
        df = df[df['Date'] <= end_date]

    # שליחת הנתונים לטמפלט
    return render_template("demo_profile.html", data=df)

# -------------------------
# RUN APP
# -------------------------
if __name__ == "__main__":
    app.run(debug=True)
