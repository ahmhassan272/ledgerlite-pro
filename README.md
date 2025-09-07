# LedgerLite Pro – Multi‑Account Expense & Budget Suite (Flask)

A polished personal finance app with **multiple accounts**, **budgets**, a colourful **dashboard**, CSV export, and **public JSON APIs**. Built with **Flask, SQLAlchemy, Flask‑Login, WTForms, Chart.js, Bootstrap 5** (custom theme).

![Dashboard](docs/screenshot-dashboard.png)
![Add Expense](docs/screenshot-add.png)
![Budgets](docs/screenshot-budgets.png)

## Features
- Authentication (register/login/logout)
- Accounts (GBP/USD/EUR), expenses with filters, CSV export
- Dashboard KPIs + charts (category doughnut & monthly trend line)
- Budgets per category per month with progress bars and colour thresholds
- Public JSON APIs:
  - `GET /api/expenses` – last 100 expenses
  - `GET /api/summary/<YYYY-MM>` – spend by category + budgets
- Demo `/seed` route creates a user, accounts, expenses, and budgets

## Setup
```bash
python -m venv venv
source venv/bin/activate   # Windows: venv\Scripts\activate
pip install --upgrade pip
pip install -r requirements.txt
python app.py
```
Then visit **http://127.0.0.1:5000/seed** and log in.

## Project Structure
```
ledgerlite_pro/
├─ app.py
├─ requirements.txt
├─ templates/
│  ├─ layout.html
│  ├─ login.html
│  ├─ register.html
│  ├─ dashboard.html
│  ├─ accounts.html
│  ├─ expenses.html
│  └─ budgets.html
└─ docs/
   ├─ screenshot-dashboard.png
   ├─ screenshot-add.png
   └─ screenshot-budgets.png
```

## Notes on Screenshots
The screenshots illustrate **actual user flows** (dashboard after seeding, adding an expense, and budgets view). For your repo, you can replace them with real captures from your local run by keeping the same filenames under `docs/`.
