import os, io, csv, json
from datetime import datetime, date, timedelta
from collections import defaultdict
from flask import Flask, render_template, request, redirect, url_for, flash, jsonify, send_file
from flask_login import LoginManager, login_user, login_required, logout_user, current_user, UserMixin
from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField, SubmitField, DecimalField, DateField, SelectField
from wtforms.validators import DataRequired, Email, Length, NumberRange, Optional
from sqlalchemy import create_engine, Column, Integer, String, Float, Date, ForeignKey, DateTime
from sqlalchemy.orm import sessionmaker, declarative_base, relationship
from werkzeug.security import generate_password_hash, check_password_hash

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
DB_PATH = os.path.join(BASE_DIR, 'ledgerlite.db')

app = Flask(__name__)
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'dev-secret')

login_manager = LoginManager(app)
login_manager.login_view = 'login'

engine = create_engine(f"sqlite:///{DB_PATH}", echo=False, future=True)
SessionLocal = sessionmaker(bind=engine)
Base = declarative_base()

# ---------------- Models ----------------
class User(Base, UserMixin):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True)
    email = Column(String(255), unique=True, nullable=False)
    name = Column(String(120), nullable=False)
    password_hash = Column(String(255), nullable=False)
    accounts = relationship("Account", back_populates="owner")
    budgets = relationship("Budget", back_populates="owner")

    def set_password(self, pw): self.password_hash = generate_password_hash(pw)
    def check_password(self, pw): return check_password_hash(self.password_hash, pw)

class Account(Base):
    __tablename__ = "accounts"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    name = Column(String(120), nullable=False)
    currency = Column(String(10), default="GBP")
    owner = relationship("User", back_populates="accounts")
    expenses = relationship("Expense", back_populates="account", cascade="all, delete")

class Expense(Base):
    __tablename__ = "expenses"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    account_id = Column(Integer, ForeignKey("accounts.id"))
    category = Column(String(50), nullable=False)
    amount = Column(Float, nullable=False)
    date = Column(Date, nullable=False)
    note = Column(String(255), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    account = relationship("Account", back_populates="expenses")

class Budget(Base):
    __tablename__ = "budgets"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    month = Column(String(7), nullable=False)  # YYYY-MM
    category = Column(String(50), nullable=False)
    monthly_limit = Column(Float, nullable=False)
    owner = relationship("User", back_populates="budgets")

Base.metadata.create_all(engine)

# ---------------- Forms ----------------
class RegisterForm(FlaskForm):
    name = StringField("Name", validators=[DataRequired(), Length(max=120)])
    email = StringField("Email", validators=[DataRequired(), Email()])
    password = PasswordField("Password", validators=[DataRequired(), Length(min=6)])
    submit = SubmitField("Create account")

class LoginForm(FlaskForm):
    email = StringField("Email", validators=[DataRequired(), Email()])
    password = PasswordField("Password", validators=[DataRequired()])
    submit = SubmitField("Login")

class AccountForm(FlaskForm):
    name = StringField("Account name", validators=[DataRequired(), Length(max=120)])
    currency = SelectField("Currency", choices=[("GBP","GBP"),("USD","USD"),("EUR","EUR")])
    submit = SubmitField("Save account")

class ExpenseForm(FlaskForm):
    account_id = SelectField("Account", coerce=int, validators=[DataRequired()])
    category = SelectField("Category", choices=[("Food","Food"),("Transport","Transport"),("Rent","Rent"),("Shopping","Shopping"),("Bills","Bills"),("Other","Other")])
    amount = DecimalField("Amount", validators=[DataRequired(), NumberRange(min=0)])
    date = DateField("Date", validators=[DataRequired()])
    note = StringField("Note", validators=[Optional(), Length(max=255)])
    submit = SubmitField("Add expense")

class BudgetForm(FlaskForm):
    month = StringField("Month (YYYY-MM)", validators=[DataRequired(), Length(min=7, max=7)])
    category = SelectField("Category", choices=[("Food","Food"),("Transport","Transport"),("Rent","Rent"),("Shopping","Shopping"),("Bills","Bills"),("Other","Other")])
    monthly_limit = DecimalField("Monthly limit", validators=[DataRequired(), NumberRange(min=0)])
    submit = SubmitField("Save budget")

# ---------------- Auth ----------------
@login_manager.user_loader
def load_user(user_id):
    db = SessionLocal()
    return db.get(User, int(user_id))

@app.route("/register", methods=["GET","POST"])
def register():
    form = RegisterForm()
    if form.validate_on_submit():
        db = SessionLocal()
        if db.query(User).filter_by(email=form.email.data).first():
            flash("Email already registered.", "warning")
        else:
            u = User(email=form.email.data, name=form.name.data)
            u.set_password(form.password.data)
            db.add(u); db.commit()
            # create a default account
            acc = Account(user_id=u.id, name="Personal", currency="GBP")
            db.add(acc); db.commit()
            flash("Account created. Please log in.", "success")
            return redirect(url_for('login'))
    return render_template("register.html", form=form)

@app.route("/login", methods=["GET","POST"])
def login():
    form = LoginForm()
    if form.validate_on_submit():
        db = SessionLocal()
        u = db.query(User).filter_by(email=form.email.data).first()
        if u and u.check_password(form.password.data):
            login_user(u)
            flash("Logged in.", "success")
            return redirect(url_for('dashboard'))
        flash("Invalid credentials.", "danger")
    return render_template("login.html", form=form)

@app.route("/logout")
@login_required
def logout():
    logout_user()
    flash("Logged out.", "info")
    return redirect(url_for('login'))

# ---------------- Views ----------------
@app.route("/")
@login_required
def dashboard():
    db = SessionLocal()
    accounts = db.query(Account).filter_by(user_id=current_user.id).all()
    # last 60 expenses
    items = db.query(Expense).filter_by(user_id=current_user.id).order_by(Expense.date.desc()).limit(60).all()
    total = round(sum([float(i.amount or 0) for i in items]),2)
    by_cat = defaultdict(float)
    for i in items: by_cat[i.category] += float(i.amount or 0)
    labels = list(by_cat.keys())
    values = [round(by_cat[k],2) for k in labels]
    # monthly trend
    monthly = defaultdict(float)
    for i in items:
        key = i.date.strftime("%Y-%m")
        monthly[key] += float(i.amount or 0)
    trend = [[k, round(v,2)] for k,v in sorted(monthly.items())]
    # budgets this month
    ym = date.today().strftime("%Y-%m")
    budgets = db.query(Budget).filter_by(user_id=current_user.id, month=ym).all()
    spent_by_cat = by_cat
    return render_template("dashboard.html", accounts=accounts, total=total, labels=labels, values=values, trend=trend, budgets=budgets, spent_by_cat=spent_by_cat, month=ym)

@app.route("/accounts", methods=["GET","POST"])
@login_required
def accounts():
    db = SessionLocal()
    form = AccountForm()
    if form.validate_on_submit():
        acc = Account(user_id=current_user.id, name=form.name.data, currency=form.currency.data)
        db.add(acc); db.commit()
        flash("Account created.", "success")
        return redirect(url_for('accounts'))
    items = db.query(Account).filter_by(user_id=current_user.id).all()
    return render_template("accounts.html", form=form, items=items)

@app.route("/expenses", methods=["GET","POST"])
@login_required
def expenses():
    db = SessionLocal()
    form = ExpenseForm()
    form.account_id.choices = [(a.id, f"{a.name} ({a.currency})") for a in db.query(Account).filter_by(user_id=current_user.id).all()]
    if not form.account_id.choices:
        flash("Create an account first.", "warning")
        return redirect(url_for('accounts'))
    if form.validate_on_submit():
        e = Expense(
            user_id=current_user.id,
            account_id=form.account_id.data,
            category=form.category.data,
            amount=float(form.amount.data),
            date=form.date.data,
            note=form.note.data
        )
        db.add(e); db.commit()
        flash("Expense added.", "success")
        return redirect(url_for('expenses'))
    # filters
    q = db.query(Expense).filter_by(user_id=current_user.id).order_by(Expense.date.desc(), Expense.id.desc())
    cat = request.args.get("category"); acc = request.args.get("account", type=int)
    if cat: q = q.filter(Expense.category==cat)
    if acc: q = q.filter(Expense.account_id==acc)
    items = q.limit(200).all()
    accounts = db.query(Account).filter_by(user_id=current_user.id).all()
    return render_template("expenses.html", form=form, items=items, accounts=accounts)

@app.route("/budgets", methods=["GET","POST"])
@login_required
def budgets():
    db = SessionLocal()
    form = BudgetForm()
    if form.validate_on_submit():
        b = Budget(user_id=current_user.id, month=form.month.data, category=form.category.data, monthly_limit=float(form.monthly_limit.data))
        db.add(b); db.commit()
        flash("Budget saved.", "success")
        return redirect(url_for('budgets'))
    items = db.query(Budget).filter_by(user_id=current_user.id).order_by(Budget.month.desc()).all()
    return render_template("budgets.html", form=form, items=items)

# ---------------- CSV Export ----------------
@app.route("/export.csv")
@login_required
def export_csv():
    db = SessionLocal()
    items = db.query(Expense).filter_by(user_id=current_user.id).order_by(Expense.date.asc()).all()
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["date","account","category","amount","note"])
    for i in items:
        w.writerow([i.date.isoformat(), i.account.name, i.category, f"{float(i.amount or 0):.2f}", i.note or ""])
    buf.seek(0)
    return send_file(io.BytesIO(buf.getvalue().encode("utf-8")), mimetype="text/csv", as_attachment=True, download_name="expenses.csv")

# ---------------- Public JSON APIs ----------------
@app.route("/api/expenses")
@login_required
def api_expenses():
    db = SessionLocal()
    items = db.query(Expense).filter_by(user_id=current_user.id).order_by(Expense.date.desc()).limit(100).all()
    return jsonify([{"id":i.id,"date":i.date.isoformat(),"account":i.account.name,"category":i.category,"amount":i.amount,"note":i.note} for i in items])

@app.route("/api/summary/<ym>")
@login_required
def api_summary(ym):
    db = SessionLocal()
    # ym format: 'YYYY-MM'
    start = datetime.strptime(ym+"-01","%Y-%m-%d").date()
    end = (start.replace(day=28) + timedelta(days=4)).replace(day=1)
    items = db.query(Expense).filter(Expense.user_id==current_user.id).filter(Expense.date>=start).filter(Expense.date<end).all()
    by_cat = defaultdict(float)
    for i in items: by_cat[i.category]+=float(i.amount or 0)
    budgets = db.query(Budget).filter_by(user_id=current_user.id, month=ym).all()
    limits = {b.category: float(b.monthly_limit) for b in budgets}
    return jsonify({"month": ym, "spent": by_cat, "budgets": limits})

# ---------------- Seed demo ----------------
@app.route("/seed")
def seed():
    db = SessionLocal()
    if not db.query(User).filter_by(email="demo@ledgerlite.local").first():
        u = User(email="demo@ledgerlite.local", name="Demo User"); u.set_password("password123")
        db.add(u); db.commit()
        a1 = Account(user_id=u.id, name="Personal", currency="GBP"); a2 = Account(user_id=u.id, name="Travel", currency="GBP")
        db.add_all([a1,a2]); db.commit()
        from random import choice, uniform, randint
        cats = ["Food","Transport","Rent","Shopping","Bills","Other"]
        today = date.today()
        for d in range(1,45):
            for _ in range(randint(0,2)):
                db.add(Expense(user_id=u.id, account_id=a1.id, category=choice(cats), amount=round(uniform(3,60),2), date=today - timedelta(days=d), note=""))
        db.add(Budget(user_id=u.id, month=today.strftime("%Y-%m"), category="Food", monthly_limit=200))
        db.add(Budget(user_id=u.id, month=today.strftime("%Y-%m"), category="Transport", monthly_limit=120))
        db.commit()
    flash("Seeded demo data.", "info")
    return redirect(url_for('login'))

if __name__ == "__main__":
    app.run(debug=True)
