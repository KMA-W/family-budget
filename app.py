import streamlit as st
import pandas as pd
import sqlite3
from datetime import datetime, timedelta
import hashlib
import secrets
from pypdf import PdfReader
from io import BytesIO
from rapidfuzz import fuzz, process

# ... existing imports ...

# ... existing code up to seed_data ...

# Page config
st.set_page_config(
    page_title="Family Finance Manager",
    page_icon="💰",
    layout="wide",
    initial_sidebar_state="collapsed"
)

# Comprehensive readability fix
st.markdown("""
<style>
    .stApp { background-color: #ffffff !important; }
    .stApp * { color: #1d1d1f !important; }
    
    /* Bigger app-style buttons */
    .stButton > button {
        width: 100% !important;
        height: 90px !important;
        min-height: 90px !important;
        font-size: 15px !important;
        font-weight: 700 !important;
        border-radius: 22px !important;
        background: linear-gradient(145deg, #0A84FF, #5E5CE6) !important;
        color: white !important;
        border: none !important;
        box-shadow: 0 6px 16px rgba(10,132,255,0.25) !important;
    }
    .stButton > button:hover {
        transform: translateY(-2px);
        box-shadow: 0 8px 20px rgba(10,132,255,0.35) !important;
    }
    .stButton > button * { color: white !important; font-weight: 700 !important; }
    
    /* Login and all text inputs - force light */
    .stTextInput > div > div > input,
    .stTextInput input,
    input[type="text"],
    input[type="password"] {
        background-color: #ffffff !important;
        color: #1d1d1f !important;
        border: 1px solid #c7c7cc !important;
        border-radius: 8px !important;
    }
    .stTextInput label {
        color: #1d1d1f !important;
    }
    .stDateInput * {
        background-color: #ffffff !important;
        color: #1d1d1f !important;
    }
    
    /* Alerts */
    .stAlert, [data-testid="stAlert"] {
        background-color: #f2f2f7 !important;
        color: #1d1d1f !important;
    }
    .stAlert * { color: #1d1d1f !important; }
</style>
""", unsafe_allow_html=True)

# Database setup
def init_db():
    conn = sqlite3.connect('finance.db')
    c = conn.cursor()
    # Users table
    c.execute('''CREATE TABLE IF NOT EXISTS users
                 (id INTEGER PRIMARY KEY, username TEXT UNIQUE, password_hash TEXT, email TEXT, is_admin INTEGER DEFAULT 0,
                  last_login TEXT, theme TEXT DEFAULT 'bold')''')
    # Recurring expenses
    c.execute('''CREATE TABLE IF NOT EXISTS expenses
                 (id INTEGER PRIMARY KEY, name TEXT, amount REAL, frequency TEXT, next_due TEXT,
                  category TEXT, notes TEXT, account_number TEXT, current_balance REAL, apr REAL,
                  interest_amount REAL, min_payment REAL, past_due_amount REAL, past_due_status TEXT,
                  who_paying TEXT, created_by TEXT)''')
    # Monthly credits
    c.execute('''CREATE TABLE IF NOT EXISTS credits
                 (id INTEGER PRIMARY KEY, month TEXT, amount REAL, notes TEXT, updated_by TEXT, updated_at TEXT)''')
    # Unexpected big bills
    c.execute('''CREATE TABLE IF NOT EXISTS unexpected_bills
                 (id INTEGER PRIMARY KEY, name TEXT, total_owed REAL, amount_paid REAL, remaining REAL,
                  due_date TEXT, who_paying TEXT, category TEXT, notes TEXT, status TEXT, created_by TEXT)''')
    # Outstanding items / tracking
    c.execute('''CREATE TABLE IF NOT EXISTS outstanding
                 (id INTEGER PRIMARY KEY, username TEXT, item TEXT, status TEXT DEFAULT 'open', created_at TEXT)''')
    # Payment history
    c.execute('''CREATE TABLE IF NOT EXISTS payment_history
                 (id INTEGER PRIMARY KEY, expense_id INTEGER, expense_name TEXT, amount REAL,
                  paid_date TEXT, paid_by TEXT)''')
    c.execute('CREATE INDEX IF NOT EXISTS idx_docs_folder ON organized_docs(folder)')
    c.execute('CREATE INDEX IF NOT EXISTS idx_expenses_due ON expenses(next_due)')
    c.execute('CREATE INDEX IF NOT EXISTS idx_expenses_category ON expenses(category)')
    c.execute('CREATE INDEX IF NOT EXISTS idx_unexpected_status ON unexpected_bills(status)')
    c.execute('CREATE INDEX IF NOT EXISTS idx_users_username ON users(username)')
    conn.commit()
    conn.close()

def create_calendar_event(summary, description, start_date):
    """Create a Google Calendar event. Requires calendar scope on the service account."""
    try:
        from google.oauth2 import service_account
        from googleapiclient.discovery import build
        import json
        # Re-use the same service account key if uploaded, or secrets
        # For simplicity this expects the key in session or secrets
        st.info("Calendar invite requires the service account to have Calendar access and the calendar shared with it.")
        return False, "Calendar setup needed"
    except Exception as e:
        return False, str(e)
    """Send email using Gmail app password. Set secrets in Streamlit Cloud."""
    import smtplib
    from email.mime.text import MIMEText
    try:
        # These should be set as Streamlit secrets
        gmail_user = st.secrets.get("GMAIL_USER", "")
        gmail_pass = st.secrets.get("GMAIL_APP_PASSWORD", "")
        if not gmail_user or not gmail_pass:
            return False, "Gmail secrets not set"
        msg = MIMEText(body)
        msg['Subject'] = subject
        msg['From'] = gmail_user
        msg['To'] = to_email
        with smtplib.SMTP_SSL('smtp.gmail.com', 465) as server:
            server.login(gmail_user, gmail_pass)
            server.send_message(msg)
        return True, "Sent"
    except Exception as e:
        return False, str(e)
    return hashlib.sha256(password.encode()).hexdigest()

def seed_data():
    conn = sqlite3.connect('finance.db')
    c = conn.cursor()
    # Default admin user
    c.execute("SELECT COUNT(*) FROM users")
    if c.fetchone()[0] == 0:
        c.execute("INSERT INTO users (username, password_hash, email, is_admin) VALUES (?,?,?,?)",
                  ("kim", hash_password("password"), "kim@example.com", 1))
        c.execute("INSERT INTO users (username, password_hash, email, is_admin) VALUES (?,?,?,?)",
                  ("atlas", hash_password("password"), "atlas@example.com", 0))
    # Always ensure key Atlas + household items exist
    atlas_items = [
        ("Nissan loan", 450, "Monthly", "2026-12-15", "Debt Payment", "Atlas vehicle", "", 18500, 6.5, 0, 450, 0, "No", "Atlas", "system"),
        ("Jeep loan", 520, "Monthly", "2026-12-15", "Debt Payment", "Atlas vehicle", "", 22000, 7.2, 0, 520, 0, "No", "Atlas", "system"),
        ("Auto-Owners insurance", 670, "Monthly", "2026-12-16", "Insurance", "Past due, autopay off", "54-903606-01", 1341.03, 0, 0, 670, 1341.03, "Yes", "Atlas", "system"),
        ("Discover card", 150, "Monthly", "", "Debt Payment", "Atlas", "", 3200, 22.0, 0, 150, 0, "No", "Atlas", "system"),
        ("AOC / other", 80, "Monthly", "", "Debt Payment", "Atlas", "", 900, 18.0, 0, 80, 0, "No", "Atlas", "system"),
        ("Aqua Finance RV", 350, "Monthly", "2026-12-20", "Debt Payment", "RV payment", "", 28000, 9.5, 0, 350, 0, "No", "Atlas", "system"),
        ("Mortgage", 1800, "Monthly", "", "Housing", "Household", "", 0, 0, 0, 0, 0, "No", "Atlas", "system"),
        ("Electric", 180, "Monthly", "", "Utility", "", "", 0, 0, 0, 0, 0, "No", "Atlas", "system"),
        ("HOA", 75, "Monthly", "", "Housing", "", "", 0, 0, 0, 0, 0, "No", "Atlas", "system"),
        ("ATRX film series", 500, "Monthly", "", "Other", "$2,500 of $5,000 paid; ends ~May 2027", "", 2500, 0, 0, 500, 0, "No", "Kim", "system"),
    ]
    for item in atlas_items:
        c.execute("SELECT COUNT(*) FROM expenses WHERE name=?", (item[0],))
        if c.fetchone()[0] == 0:
            c.execute('''INSERT INTO expenses (name, amount, frequency, next_due, category, notes,
                         account_number, current_balance, apr, interest_amount, min_payment,
                         past_due_amount, past_due_status, who_paying, created_by)
                         VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)''', item)
    conn.commit()
    # Seed original Kim expenses if none exist
    c.execute("SELECT COUNT(*) FROM expenses")
    if c.fetchone()[0] == 0:
        
        unexpected = [
            ("Auto-Owners insurance past due", 1341.03, 0, 1341.03, "2026-12-16", "Atlas", "Insurance", "Policy 54-903606-01, autopay OFF", "Open", "system"),
            ("Banner Life annual", 1167.45, 0, 1167.45, "2026-12-05", "Kim", "Insurance", "Policy ending 4735", "Open", "system"),
            ("Illinois Tollway (Jeep)", 511.60, 0, 511.60, "2026-12-10", "Atlas", "Tolls", "", "Open", "system"),
        ]
        c.executemany('''INSERT INTO unexpected_bills (name, total_owed, amount_paid, remaining, due_date,
                         who_paying, category, notes, status, created_by)
                         VALUES (?,?,?,?,?,?,?,?,?,?)''', unexpected)
    conn.commit()
    conn.close()

init_db()
seed_data()

def hash_password(password):
    return hashlib.sha256(password.encode()).hexdigest()

def verify_password(password, hash_val):
    return hash_password(password) == hash_val

# Simple session state for auth
if 'logged_in' not in st.session_state:
    st.session_state.logged_in = False
if 'username' not in st.session_state:
    st.session_state.username = None
if 'is_admin' not in st.session_state:
    st.session_state.is_admin = False
if 'page' not in st.session_state:
    st.session_state.page = 'dashboard'

# Login page
def login_page():
    st.title("💰 Family Finance Manager")
    st.markdown("### Login")
    
    tab1, tab2 = st.tabs(["Login", "Forgot Password"])
    
    with tab1:
        username = st.text_input("Username")
        password = st.text_input("Password", type="password")
        if st.button("Login", type="primary"):
            conn = sqlite3.connect('finance.db')
            c = conn.cursor()
            c.execute("SELECT password_hash, is_admin FROM users WHERE username=?", (username,))
            result = c.fetchone()
            conn.close()
            if result and verify_password(password, result[0]):
                st.session_state.logged_in = True
                st.session_state.username = username
                st.session_state.is_admin = bool(result[1])
                # Update last login
                conn = sqlite3.connect('finance.db')
                c = conn.cursor()
                c.execute("UPDATE users SET last_login=? WHERE username=?", (datetime.now().isoformat(), username))
                conn.commit()
                conn.close()
                st.rerun()
            else:
                st.error("Invalid username or password")
    
    with tab2:
        st.info("Password reset: Enter your username and email. A reset link will be sent (placeholder for now).")
        reset_user = st.text_input("Username for reset")
        reset_email = st.text_input("Email")
        if st.button("Send Reset Link"):
            st.success("Reset instructions sent (demo mode). In full version this emails a secure link.")

# Dashboard
def check_upcoming_bills():
    """Show automatic reminders for bills due soon or past due."""
    conn = sqlite3.connect('finance.db')
    df = pd.read_sql_query("SELECT name, next_due, amount, who_paying, past_due_status FROM expenses WHERE next_due != ''", conn)
    conn.close()
    if df.empty:
        return
    from datetime import datetime, timedelta
    today = datetime.now().date()
    soon = []
    past = []
    for _, row in df.iterrows():
        try:
            due = datetime.strptime(str(row['next_due'])[:10], "%Y-%m-%d").date()
            if due < today or row['past_due_status'] == 'Yes':
                past.append(row)
            elif due <= today + timedelta(days=7):
                soon.append(row)
        except:
            pass
    if past:
        st.warning("**Past due:** " + ", ".join([f"{r['name']} ({r['who_paying']})" for r in past[:5]]))
    if soon:
        st.info("**Due within 7 days:** " + ", ".join([f"{r['name']} on {r['next_due']}" for r in soon[:5]]))
def dashboard():
    st.title(f"💰 Welcome, {st.session_state.username}")
    check_upcoming_bills()
    
    # Pull real data
    conn = sqlite3.connect('finance.db')
    exp_df = pd.read_sql_query("SELECT amount, current_balance FROM expenses", conn)
    unexp_df = pd.read_sql_query("SELECT remaining FROM unexpected_bills WHERE status='Open'", conn)
    conn.close()
    
    monthly_min = exp_df['amount'].sum() if not exp_df.empty else 0
    total_debt = exp_df['current_balance'].sum() if not exp_df.empty else 0
    unexpected_total = unexp_df['remaining'].sum() if not unexp_df.empty else 0
    
    # Top summary section
    col1, col2, col3 = st.columns(3)
    with col1:
        st.markdown(f'<div class="summary-card"><b>Monthly minimums</b><br>${monthly_min:,.2f}</div>', unsafe_allow_html=True)
    with col2:
        st.markdown(f'<div class="summary-card"><b>Total debt balances</b><br>${total_debt:,.2f}</div>', unsafe_allow_html=True)
    with col3:
        st.markdown(f'<div class="summary-card"><b>Open unexpected bills</b><br>${unexpected_total:,.2f}</div>', unsafe_allow_html=True)
    
    goal_text = "No savings goal set"
    conn = sqlite3.connect('finance.db')
    c = conn.cursor()
    c.execute("SELECT name, target, saved FROM savings_goals ORDER BY id DESC LIMIT 1")
    g = c.fetchone()
    conn.close()
    if g and g[1] > 0:
        goal_text = f"{g[0]} ${g[2]:,.0f} / ${g[1]:,.0f}"
    st.markdown(f"**Next debt payoff progress:** CareCredit  |  **Savings goal:** {goal_text}")
    
    st.markdown("### Key progress")
    # Only the items the user wants highlighted
    st.caption(f"Monthly minimums — ${monthly_min:,.2f}")
    st.progress(min(monthly_min / 10000, 1.0))
    
    st.caption(f"Total debt balances — ${total_debt:,.2f}")
    st.progress(min(total_debt / 200000, 1.0))
    
    st.caption(f"Open unexpected bills — ${unexpected_total:,.2f}")
    st.progress(min(unexpected_total / 5000, 1.0) if unexpected_total else 0.0)
    
    st.caption("Next debt payoff: CareCredit — $635 left")
    st.progress(0.12)
    
    # ATRX progress
    st.caption("ATRX film series — $2,500 of $5,000 paid")
    st.progress(0.5)
    
    # Savings
    conn = sqlite3.connect('finance.db')
    c = conn.cursor()
    c.execute("SELECT name, target, saved FROM savings_goals ORDER BY id DESC LIMIT 1")
    g = c.fetchone()
    conn.close()
    if g and g[1] > 0:
        pct = min(g[2] / g[1], 1.0)
        st.caption(f"Savings goal: {g[0]} — ${g[2]:,.0f} / ${g[1]:,.0f}")
        st.progress(pct)
    else:
        st.caption("Savings goal: Not set")
        st.progress(0.0)
    
    st.markdown("""
    <div style="background:#e8f4fd; color:#1d1d1f; padding:12px 16px; border-radius:10px; border-left:4px solid #007AFF; margin:10px 0;">
    To keep numbers accurate, please mark items as Paid when you pay them and update Credits monthly.
    </div>
    """, unsafe_allow_html=True)
    
    st.markdown("---")
    st.markdown("### Quick Actions")
    
    # Big buttons grid
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        if st.button("📅 Upcoming"):
            st.session_state.page = 'upcoming'
            st.rerun()
    with col2:
        if st.button("💰 Monthly Total"):
            st.session_state.page = 'monthly'
            st.rerun()
    with col3:
        if st.button("➕ Add Expense"):
            st.session_state.page = 'add_expense'
            st.rerun()
    with col4:
        if st.button("📋 All Expenses"):
            st.session_state.page = 'all_expenses'
            st.rerun()
    
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        if st.button("✅ Mark as Paid"):
            st.session_state.page = 'mark_paid'
            st.rerun()
    with col2:
        if st.button("💵 Credits"):
            st.session_state.page = 'credits'
            st.rerun()
    with col3:
        if st.button("🧾 Unexpected Big Bill"):
            st.session_state.page = 'unexpected'
            st.rerun()
    with col4:
        if st.button("📄 Upload Statement"):
            st.session_state.page = 'upload'
            st.rerun()
    
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        if st.button("📅 Monthly Plan"):
            st.session_state.page = 'monthly_plan'
            st.rerun()
    with col2:
        if st.button("📈 Payoff Plan"):
            st.session_state.page = 'payoff_plan'
            st.rerun()
    with col3:
        if st.button("📊 Reports"):
            st.session_state.page = 'reports'
            st.rerun()
    with col4:
        if st.button("☁️ Drive Sync"):
            st.session_state.page = 'drive_sync'
            st.rerun()
    
    col1, col2, col3 = st.columns(3)
    with col1:
        if st.button("🎯 Savings Goals"):
            st.session_state.page = 'goals'
            st.rerun()
    with col2:
        if st.button("📁 Organized Files"):
            st.session_state.page = 'organized'
            st.rerun()
    with col3:
        if st.button("⚙️ Settings"):
            st.session_state.page = 'settings'
            st.rerun()
    col1, col2 = st.columns(2)
    with col1:
        if st.button("🔔 Reminders"):
            st.session_state.page = 'reminders'
            st.rerun()

def upload_statement():
    st.title("📄 Upload Statement")
    st.write("Upload a PDF, image, or CSV. Review the matches, edit anything that’s wrong, then save.")
    
    uploaded = st.file_uploader("Choose a statement", type=["pdf", "png", "jpg", "jpeg", "csv"])
    
    if uploaded:
        text = ""
        if uploaded.type == "application/pdf":
            reader = PdfReader(BytesIO(uploaded.read()))
            for page in reader.pages:
                text += page.extract_text() or ""
        elif uploaded.type.startswith("image"):
            st.image(uploaded)
            text = "[Image — full OCR would run here]"
        elif uploaded.type == "text/csv":
            df = pd.read_csv(uploaded)
            st.dataframe(df)
            text = df.to_string()
        
        if text:
            folder = organize_document(uploaded.name, text)
            if 'organized_docs' not in st.session_state:
                st.session_state.organized_docs = []
            st.session_state.organized_docs.append({"name": uploaded.name, "folder": folder})
            st.success(f"Document organized into: **{folder}**")
            
            with st.expander("Raw extracted text"):
                st.text_area("", text[:3000], height=150)
            
            # Improved matching
            conn = sqlite3.connect('finance.db')
            expenses = pd.read_sql_query("SELECT id, name, current_balance, min_payment, next_due, category FROM expenses", conn)
            
            # Extract candidate numbers
            numbers = re.findall(r'\$?[\d,]+\.?\d*', text)
            numbers = [float(n.replace('$','').replace(',','')) for n in numbers if n.replace('$','').replace(',','').replace('.','').isdigit()]
            
            st.subheader("Review & Edit Matches (Fuzzy)")
            updates = []
            
            # Fuzzy match
            expense_names = expenses['name'].tolist()
            matches = process.extract(text, expense_names, scorer=fuzz.partial_ratio, limit=8, score_cutoff=55)
            
            matched_ids = set()
            for match_name, score, _ in matches:
                exp_row = expenses[expenses['name'] == match_name]
                if exp_row.empty:
                    continue
                exp = exp_row.iloc[0]
                matched_ids.add(exp['id'])
                with st.container():
                    st.markdown(f"**Match ({int(score)}%): {exp['name']}**")
                    col1, col2, col3, col4, col5 = st.columns(5)
                    with col1:
                        new_balance = st.number_input("New balance", value=float(exp['current_balance'] or 0), key=f"bal_{exp['id']}")
                    with col2:
                        new_min = st.number_input("New min payment", value=float(exp['min_payment'] or 0), key=f"min_{exp['id']}")
                    with col3:
                        categories = ["Subscription", "Insurance", "Utility", "Debt Payment", "Housing", "Groceries", "Gas", "Medical", "Tolls", "Other"]
                        new_category = st.selectbox("Category", categories, key=f"cat_{exp['id']}")
                    with col4:
                        note_options = ["Water", "Electric", "Gas", "Car insurance", "Health insurance", "Rent/Mortgage", "Groceries", "Gas for vehicles", "Phone", "Internet", "Medical bill", "Toll", "Other"]
                        note_search = st.text_input("Note (type to filter)", key=f"note_search_{exp['id']}")
                        filtered_notes = [n for n in note_options if note_search.lower() in n.lower()] if note_search else note_options
                        new_note = st.selectbox("Select note", filtered_notes, key=f"note_{exp['id']}")
                    with col5:
                        apply = st.checkbox("Apply", key=f"apply_{exp['id']}")
                    if apply:
                        updates.append((new_balance, new_min, new_category, new_note, exp['id']))
                    st.divider()
            
            if not matched_ids:
                st.info("No fuzzy matches found. You can still update expenses manually.")
            
            if updates and st.button("Save Selected Updates", type="primary"):
                for bal, minp, cat, note, eid in updates:
                    c = conn.cursor()
                    c.execute("UPDATE expenses SET current_balance=?, min_payment=?, category=?, notes=? WHERE id=?", 
                              (bal, minp, cat, note, eid))
                conn.commit()
                st.success(f"Updated {len(updates)} expense(s)")
                st.session_state.page = 'dashboard'
                st.rerun()
            
            conn.close()
    
    if st.button("← Back to Dashboard", key="upload_back"):
        st.session_state.page = 'dashboard'
        st.rerun()
def add_expense():
    st.title("➕ Add Recurring Expense")
    with st.form("expense_form"):
        name = st.text_input("Name")
        amount = st.number_input("Amount", min_value=0.0, format="%.2f")
        frequency = st.selectbox("How often?", ["Monthly", "Weekly", "Every 2 weeks", "Yearly", "Every 3 months", "Other"])
        next_due = st.date_input("Next due date")
        category = st.selectbox("Category", ["Subscription", "Insurance", "Utility", "Debt Payment", "Housing", "Groceries", "Gas", "Medical", "Tolls", "Other"])
        notes_search = st.text_input("Note (type to filter)")
        note_options = ["Water", "Electric", "Gas", "Car insurance", "Health insurance", "Rent/Mortgage", "Groceries", "Gas for vehicles", "Phone", "Internet", "Medical bill", "Toll", "Other"]
        filtered = [n for n in note_options if notes_search.lower() in n.lower()] if notes_search else note_options
        notes = st.selectbox("Select note", filtered)
        account_number = st.text_input("Account number (or last 4)")
        current_balance = st.number_input("Current balance", min_value=0.0, format="%.2f")
        apr = st.number_input("APR / Interest rate (%)", min_value=0.0, format="%.2f")
        interest_amount = st.number_input("Interest amount", min_value=0.0, format="%.2f")
        min_payment = st.number_input("Minimum payment", min_value=0.0, format="%.2f")
        past_due_amount = st.number_input("Past due amount", min_value=0.0, format="%.2f")
        past_due_status = st.selectbox("Past due status", ["No", "Yes"])
        who_paying = st.text_input("Who is paying")
        
        submitted = st.form_submit_button("Save Expense")
        if submitted and name:
            conn = sqlite3.connect('finance.db')
            c = conn.cursor()
            c.execute('''INSERT INTO expenses (name, amount, frequency, next_due, category, notes,
                         account_number, current_balance, apr, interest_amount, min_payment,
                         past_due_amount, past_due_status, who_paying, created_by)
                         VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)''',
                      (name, amount, frequency, str(next_due), category, notes, account_number,
                       current_balance, apr, interest_amount, min_payment, past_due_amount,
                       past_due_status, who_paying, st.session_state.username))
            conn.commit()
            conn.close()
            st.success(f"Saved: {name}")
            st.session_state.page = 'dashboard'
            st.rerun()
    if st.button("← Back to Dashboard", key="add_expense_back"):
        st.session_state.page = 'dashboard'
        st.rerun()

# Credits page
def credits_page():
    st.title("💵 Update Monthly Credits")
    with st.form("credits_form"):
        month = st.text_input("Month (e.g. December 2026)")
        amount = st.number_input("Total amount contributed this month", min_value=0.0, format="%.2f")
        notes = st.text_area("Optional note")
        if st.form_submit_button("Update Credits"):
            conn = sqlite3.connect('finance.db')
            c = conn.cursor()
            c.execute("INSERT INTO credits (month, amount, notes, updated_by, updated_at) VALUES (?,?,?,?,?)",
                      (month, amount, notes, st.session_state.username, datetime.now().isoformat()))
            conn.commit()
            conn.close()
            st.success("Credits updated")
            st.session_state.page = 'dashboard'
            st.rerun()
    if st.button("← Back", key="nav_back_1"):
        st.session_state.page = 'dashboard'
        st.rerun()

# Unexpected Big Bill page
def unexpected_page():
    st.title("🧾 Unexpected Big Bill")
    with st.form("unexpected_form"):
        name = st.text_input("Name (e.g. Hospital Bill)")
        total_owed = st.number_input("Total amount owed", min_value=0.0, format="%.2f")
        amount_paid = st.number_input("Amount paid so far", min_value=0.0, format="%.2f")
        remaining = total_owed - amount_paid
        st.write(f"Remaining: ${remaining:.2f}")
        due_date = st.date_input("Due / target payoff date")
        who_paying = st.text_input("Who is paying")
        category = st.selectbox("Category", ["Medical", "Emergency", "Tolls", "Other"])
        notes = st.text_area("Notes")
        status = st.selectbox("Status", ["Open", "Partially Paid", "Paid"])
        if st.form_submit_button("Save Bill"):
            conn = sqlite3.connect('finance.db')
            c = conn.cursor()
            c.execute('''INSERT INTO unexpected_bills (name, total_owed, amount_paid, remaining, due_date,
                         who_paying, category, notes, status, created_by)
                         VALUES (?,?,?,?,?,?,?,?,?,?)''',
                      (name, total_owed, amount_paid, remaining, str(due_date), who_paying, category, notes, status, st.session_state.username))
            conn.commit()
            conn.close()
            st.success("Saved")
            st.session_state.page = 'dashboard'
            st.rerun()
    if st.button("← Back", key="nav_back_2"):
        st.session_state.page = 'dashboard'
        st.rerun()

# Reports page (basic)
def reports_page():
    st.title("📊 Reports & Downloads")
    
    tab1, tab2, tab3 = st.tabs(["Expenses", "Plans & Checklists", "Unexpected Bills"])
    
    conn = sqlite3.connect('finance.db')
    
    with tab1:
        st.subheader("All Expenses")
        sort_by = st.selectbox("Sort by", ["Name", "Due date", "Amount", "Who is paying", "Balance"], key="rep_sort")
        order = st.radio("Order", ["Ascending", "Descending"], horizontal=True, key="rep_order")
        df = pd.read_sql_query("SELECT name, amount, frequency, next_due, category, notes, current_balance, min_payment, who_paying FROM expenses", conn)
        col_map = {"Name": "name", "Due date": "next_due", "Amount": "amount", "Who is paying": "who_paying", "Balance": "current_balance"}
        df = df.sort_values(by=col_map[sort_by], ascending=(order == "Ascending"), na_position="last")
        st.dataframe(df, use_container_width=True)
        csv = df.to_csv(index=False).encode()
        st.download_button("Download CSV", csv, "expenses.csv", "text/csv", key="exp_csv")
        
        # Excel
        from io import BytesIO
        excel_buffer = BytesIO()
        df.to_excel(excel_buffer, index=False, engine='openpyxl')
        st.download_button("Download Excel", excel_buffer.getvalue(), "expenses.xlsx", 
                           "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", key="exp_xlsx")
        
        # Simple PDF-style text
        pdf_text = df.to_string(index=False)
        st.download_button("Download as Text (print to PDF)", pdf_text, "expenses.txt", "text/plain", key="exp_txt")
    
    with tab2:
        st.subheader("Printable Monthly Checklist")
        checklist = """MONTHLY BUDGET PLAN CHECKLIST

Kim:
□ Update Credits for the month
□ Pay minimums on all debts (Sapphire, Freedom, Kia, CareCredit)
□ Send $700 car support / cover insurance
□ Cover Unexpected Big Bills
□ Transfer savings ($100 + $100)
□ Apply leftover to highest-APR debt

Atlas:
□ Auto-Owners insurance (past due + autopay)
□ Nissan and Jeep loans
□ Illinois Tollway
□ Regular household bills
"""
        st.text_area("Checklist", checklist, height=220)
        st.download_button("Download Checklist (print or save)", checklist, "monthly_checklist.txt", key="check_dl")
        
        st.subheader("Payoff Plan")
        payoff = """DEBT PAYOFF PLAN — AVALANCHE
1. CareCredit
2. Amazon Store Card
3. Chase Sapphire Preferred
4. Rollins / Orkin
5. Chase Freedom Unlimited
6. GreenState Mastercard
7. GreenState personal loan
8. Dupaco Kia Sorento

Estimated debt-free: ~September 2028
"""
        st.text_area("Payoff Plan", payoff, height=200)
        st.download_button("Download Payoff Plan", payoff, "payoff_plan.txt", key="payoff_dl")
    
    with tab3:
        unexp = pd.read_sql_query("SELECT name, total_owed, remaining, due_date, who_paying, status FROM unexpected_bills", conn)
        st.dataframe(unexp, use_container_width=True)
        if not unexp.empty:
            st.download_button("Download Unexpected Bills CSV", unexp.to_csv(index=False).encode(), "unexpected_bills.csv", key="unexp_csv")
    
    conn.close()
    if st.button("← Back", key="reports_back"):
        st.session_state.page = 'dashboard'
        st.rerun()

# Settings (basic)
def google_drive_sync():
    st.title("☁️ Sync from Google Drive")
    st.markdown("Upload your service account JSON key and paste the Folder ID.")
    
    key_file = st.file_uploader("Service account JSON key", type=["json"])
    folder_id = st.text_input("Google Drive Folder ID", value="17HI_tnuC65cvBV4BC9XXhBjryvl0Di4r")
    
    if st.button("Sync Now", type="primary") and key_file and folder_id:
        try:
            from google.oauth2 import service_account
            from googleapiclient.discovery import build
            import json
            
            key_data = json.load(key_file)
            credentials = service_account.Credentials.from_service_account_info(
                key_data, scopes=['https://www.googleapis.com/auth/drive.readonly']
            )
            service = build('drive', 'v3', credentials=credentials)
            
            # List everything in the folder (files + subfolders)
            results = service.files().list(
                q=f"'{folder_id}' in parents and trashed=false",
                pageSize=100,
                fields="files(id, name, mimeType)"
            ).execute()
            items = results.get('files', [])
            
            all_files = []
            for item in items:
                if item['mimeType'] == 'application/vnd.google-apps.folder':
                    # Look inside subfolder
                    sub = service.files().list(
                        q=f"'{item['id']}' in parents and trashed=false",
                        pageSize=100,
                        fields="files(id, name, mimeType)"
                    ).execute()
                    for f in sub.get('files', []):
                        f['folder_name'] = item['name']
                        all_files.append(f)
                else:
                    item['folder_name'] = ""
                    all_files.append(item)
            
            if not all_files:
                st.warning("No files found (checked top level and subfolders).")
            else:
                st.success(f"Found {len(all_files)} file(s)")
                for f in all_files:
                    display = f"{f.get('folder_name','')} / {f['name']}" if f.get('folder_name') else f['name']
                    st.write(f"• {display}")
                    folder = organize_document(f['name'])
                    conn = sqlite3.connect('finance.db')
                    c = conn.cursor()
                    c.execute("INSERT INTO organized_docs (name, folder, added_at) VALUES (?,?,?)",
                              (f['name'], folder, datetime.now().isoformat()))
                    conn.commit()
                    conn.close()
                    if 'organized_docs' not in st.session_state:
                        st.session_state.organized_docs = []
                    st.session_state.organized_docs.append({"name": f['name'], "folder": folder})
                st.info("Files added to Organized Documents.")
        except Exception as e:
            st.error(f"Sync failed: {str(e)}")
            st.caption("Check that the JSON is valid and the folder is shared with the service account.")
    
    if st.button("← Back", key="nav_back_4"):
        st.session_state.page = 'dashboard'
        st.rerun()

# Simple document organizer
def organize_document(filename, text=""):
    filename = filename.lower()
    text = (text or "").lower()
    combined = filename + " " + text
    
    # Extract year and month (metadata)
    year = "2026"
    month = "12"
    for y in ["2027", "2026", "2025", "2024"]:
        if y in combined:
            year = y
            break
    months = {"january":"01","february":"02","march":"03","april":"04","may":"05","june":"06",
              "july":"07","august":"08","september":"09","october":"10","november":"11","december":"12",
              "jan":"01","feb":"02","mar":"03","apr":"04","jun":"06","jul":"07","aug":"08","sep":"09","oct":"10","nov":"11","dec":"12"}
    for m, num in months.items():
        if m in combined:
            month = num
            break
    
    # Fuzzy + keyword scoring for category
    scores = {
        "Bank Statements → Kim → USAA": 0,
        "Bank Statements → Atlas → USAA": 0,
        "Car Loans → Kim → Kia → Dupaco": 0,
        "Insurance → Atlas → Auto-Owners": 0,
        "Credit Cards → Kim → Chase": 0,
        "Unexpected Bills → Tolls": 0,
    }
    
    # Keyword boosts
    if any(x in combined for x in ["usaa", "7677", "classic checking"]):
        scores["Bank Statements → Kim → USAA"] += 10
    if any(x in combined for x in ["2566", "atlas"]):
        scores["Bank Statements → Atlas → USAA"] += 10
    if any(x in combined for x in ["dupaco", "3911", "kia", "sorento"]):
        scores["Car Loans → Kim → Kia → Dupaco"] += 10
    if any(x in combined for x in ["auto-owners", "903606", "automobile"]):
        scores["Insurance → Atlas → Auto-Owners"] += 10
    if any(x in combined for x in ["chase", "sapphire", "freedom", "6904", "2742"]):
        scores["Credit Cards → Kim → Chase"] += 10
    if "toll" in combined:
        scores["Unexpected Bills → Tolls"] += 10
    
    # Fuzzy boost on filename
    for folder in scores:
        key_words = folder.lower().split(" → ")
        for word in key_words:
            if len(word) > 3 and fuzz.partial_ratio(word, filename) > 70:
                scores[folder] += 5
    
    best_folder = max(scores, key=scores.get)
    if scores[best_folder] < 5:
        best_folder = "Other Documents"
    
    return f"{best_folder} → {year} → {month}"

def monthly_plan():
    st.title("📅 Monthly Budget Plan")
    
    st.subheader("Report a change")
    change = st.text_input("What happened? (e.g. 'I didn’t get paid', 'Atlas paid the insurance', 'Verizon was higher')")
    attached = st.file_uploader("Attach a document (optional)", type=["pdf", "png", "jpg", "jpeg", "csv"])
    if st.button("Update Plan") and (change or attached):
        st.session_state.last_change = change or "Document attached"
        if attached:
            text = ""
            if attached.type == "application/pdf":
                try:
                    reader = PdfReader(BytesIO(attached.read()))
                    text = reader.pages[0].extract_text() or ""
                except:
                    text = ""
            folder = organize_document(attached.name, text)
            if 'organized_docs' not in st.session_state:
                st.session_state.organized_docs = []
            st.session_state.organized_docs.append({"name": attached.name, "folder": folder})
            st.session_state.last_attachment = attached.name
        st.success("Plan adjusted.")
    
    change_text = st.session_state.get("last_change", "").lower()
    
    kim_steps = [
        "1. Update Credits for the month",
        "2. Pay minimums on all debts (Sapphire Dec 4, Freedom Dec 20, Kia Dec 8, CareCredit 14th)",
        "3. Send $700 car support (or directly to Auto-Owners if needed)",
        "4. Cover Unexpected Big Bills (Banner Life ~$1,167, remaining insurance)",
        "5. Transfer savings ($100 own + $100 kids)",
        "6. Apply any leftover to highest-APR debt (Avalanche)"
    ]
    atlas_steps = [
        "1. Pay Auto-Owners past due ($1,341.03) and turn on autopay",
        "2. Pay Nissan and Jeep loans",
        "3. Pay Illinois Tollway ($511.60 by Dec 10)",
        "4. Cover regular bills (mortgage, electric, HOA, Discover, AOC)"
    ]
    
    if any(x in change_text for x in ["didn’t get paid", "didnt get paid", "short", "less income", "no pay"]):
        st.warning("**Income shortfall** — plan adjusted")
        kim_steps = [
            "1. Update Credits with the lower amount",
            "2. **Priority:** Pay minimums on all debts first",
            "3. Cover only the most urgent Unexpected Big Bills",
            "4. Pause savings transfers and extra debt payment",
            "5. Reduce wants spending"
        ]
    elif any(x in change_text for x in ["irs", "tax", "taxes"]):
        st.warning("**IRS / tax payment noted.** Add it as a new expense under Add Expense so it shows in the totals and reminders.")
    elif "insurance" in change_text and "paid" in change_text:
        st.success("**Insurance handled** — plan adjusted")
        atlas_steps[0] = "1. ~~Pay Auto-Owners~~ (done) — confirm autopay is on"
    elif any(x in change_text for x in ["verizon", "higher", "more than expected"]):
        st.info("**Higher bill noted** — plan adjusted")
        kim_steps.insert(3, "• Account for the higher bill in this month’s spending")
    
    st.subheader("Kim’s steps")
    for s in kim_steps:
        st.markdown(s)
    st.subheader("Atlas’s steps")
    for s in atlas_steps:
        st.markdown(s)
    
    if change_text:
        st.caption(f"Based on: {st.session_state.get('last_change', '')}")
    
    if 'organized_docs' in st.session_state and st.session_state.organized_docs:
        st.subheader("Organized Documents")
        folders = {}
        for doc in st.session_state.organized_docs:
            folders.setdefault(doc["folder"], []).append(doc["name"])
        for folder, files in sorted(folders.items(), reverse=True):
            with st.expander(folder):
                for f in files:
                    st.write(f"• {f}")
    
    if st.button("← Back", key="nav_back_6"):
        st.session_state.page = 'dashboard'
        st.rerun()

def payoff_plan():
    st.title("📈 Long-Term Debt Payoff Plan")
    method = st.radio("Choose method", ["Avalanche (highest APR first)", "Snowball (smallest balance first)", "Combo"])
    
    st.markdown("### Recommended vs Current Payments")
    st.caption("Extra $498.85 starts January 2027 and rolls to the highest-priority debt.")
    
    if "Avalanche" in method:
        data = [
            {"Debt": "CareCredit", "Current min": 80, "Recommended": 80, "Notes": "Pay first (deferred deadline)"},
            {"Debt": "Amazon Store Card", "Current min": 204.92, "Recommended": "204.92 + extra", "Notes": "Highest APR after CareCredit"},
            {"Debt": "Chase Sapphire", "Current min": 358, "Recommended": "358 + remaining extra", "Notes": ""},
            {"Debt": "Rollins / Orkin", "Current min": 323.90, "Recommended": 323.90, "Notes": ""},
            {"Debt": "Chase Freedom", "Current min": 294, "Recommended": 294, "Notes": ""},
            {"Debt": "GreenState MC", "Current min": 90, "Recommended": 90, "Notes": ""},
            {"Debt": "GreenState loan", "Current min": 429.28, "Recommended": 429.28, "Notes": ""},
            {"Debt": "Dupaco Kia", "Current min": 464.96, "Recommended": 464.96, "Notes": "Low APR"},
        ]
        st.dataframe(pd.DataFrame(data), use_container_width=True)
        st.success("Avalanche: ~Sep 2028 debt-free, saves ~$19,700 vs minimums only.")
    elif "Snowball" in method:
        data = [
            {"Debt": "CareCredit", "Current min": 80, "Recommended": 80, "Notes": "Smallest balance"},
            {"Debt": "Rollins / Orkin", "Current min": 323.90, "Recommended": "323.90 + extra", "Notes": ""},
            {"Debt": "GreenState MC", "Current min": 90, "Recommended": "90 + extra after", "Notes": ""},
            {"Debt": "Amazon", "Current min": 204.92, "Recommended": 204.92, "Notes": ""},
            {"Debt": "Chase Freedom", "Current min": 294, "Recommended": 294, "Notes": ""},
            {"Debt": "Chase Sapphire", "Current min": 358, "Recommended": 358, "Notes": ""},
            {"Debt": "GreenState loan", "Current min": 429.28, "Recommended": 429.28, "Notes": ""},
            {"Debt": "Dupaco Kia", "Current min": 464.96, "Recommended": 464.96, "Notes": ""},
        ]
        st.dataframe(pd.DataFrame(data), use_container_width=True)
        st.info("Snowball: same ~Sep 2028 date, slightly more interest than Avalanche.")
    else:
        st.markdown("""
        **Combo recommendation:**
        - CareCredit first ($80)
        - Then put the extra $498.85 on the highest-APR card (Amazon or Sapphire)
        - Keep all other minimums the same
        """)
    
    st.markdown("**Household note:** Full household plan (Kim + Atlas) is below.")
    
    st.subheader("Full Household Avalanche (Kim + Atlas)")
    household = [
        {"#": 1, "Debt": "CareCredit", "Whose": "Kim", "Balance": 635, "APR": "deferred", "Min": 80, "Paid off": "Jan 2027"},
        {"#": 2, "Debt": "Amazon", "Whose": "Kim", "Balance": 4467, "APR": "26.7%", "Min": 205, "Paid off": "May 2027"},
        {"#": 3, "Debt": "Chase Sapphire", "Whose": "Kim", "Balance": 11859, "APR": "23.9%", "Min": 358, "Paid off": "Oct 2027"},
        {"#": 4, "Debt": "Rollins", "Whose": "Kim", "Balance": 3208, "APR": "21%", "Min": 324, "Paid off": "Oct 2027"},
        {"#": 5, "Debt": "Chase Freedom", "Whose": "Kim", "Balance": 11100, "APR": "19.2%", "Min": 294, "Paid off": "Jan 2028"},
        {"#": 6, "Debt": "GreenState MC", "Whose": "Kim", "Balance": 4455, "APR": "16.3%", "Min": 90, "Paid off": "Feb 2028"},
        {"#": 7, "Debt": "Discover", "Whose": "Atlas", "Balance": 9765, "APR": "15.7%", "Min": 198, "Paid off": "Apr 2028"},
        {"#": 8, "Debt": "AOC", "Whose": "Atlas", "Balance": 8463, "APR": "14.8%", "Min": 229, "Paid off": "Jun 2028"},
        {"#": 9, "Debt": "GreenState loan", "Whose": "Kim", "Balance": 12766, "APR": "12.5%", "Min": 429, "Paid off": "Jul 2028"},
        {"#": 10, "Debt": "Dupaco Kia", "Whose": "Kim", "Balance": 28725, "APR": "8.8%", "Min": 465, "Paid off": "Dec 2028"},
        {"#": 11, "Debt": "Nissan", "Whose": "Atlas", "Balance": 32537, "APR": "7.7%", "Min": 585, "Paid off": "Apr 2029"},
        {"#": 12, "Debt": "GreenState $204", "Whose": "Atlas", "Balance": 8704, "APR": "6.8%", "Min": 204, "Paid off": "May 2029"},
        {"#": 13, "Debt": "Jeep", "Whose": "Atlas", "Balance": 39788, "APR": "6.8%", "Min": 685, "Paid off": "Aug 2029"},
    ]
    st.dataframe(pd.DataFrame(household), use_container_width=True)
    st.success("Household Avalanche: ~Aug 2029, saves ~$30,500 vs minimums only.")
    
    if st.button("← Back", key="payoff_back"):
        st.session_state.page = 'dashboard'
        st.rerun()

def settings_page():
    st.title("⚙️ Settings")
    if st.session_state.is_admin:
        st.subheader("Add a family member")
        with st.form("add_user"):
            new_user = st.text_input("Username")
            new_pass = st.text_input("Temporary password", type="password")
            new_email = st.text_input("Email (optional)")
            make_admin = st.checkbox("Make admin")
            if st.form_submit_button("Create Account"):
                if new_user and new_pass:
                    conn = sqlite3.connect('finance.db')
                    c = conn.cursor()
                    try:
                        c.execute("INSERT INTO users (username, password_hash, email, is_admin) VALUES (?,?,?,?)",
                                  (new_user, hash_password(new_pass), new_email, 1 if make_admin else 0))
                        conn.commit()
                        st.success(f"Account created for {new_user}")
                    except:
                        st.error("Username already exists")
                    conn.close()
        st.markdown("---")
        st.write("Admin tools")
    else:
        st.write("Personal settings")
    if st.button("Logout", key="logout_btn"):
        st.session_state.logged_in = False
        st.session_state.username = None
        st.rerun()
    if st.button("← Back", key="settings_back"):
        st.session_state.page = 'dashboard'
        st.rerun()

# Main router
if not st.session_state.logged_in:
    login_page()
else:
    if st.session_state.page == 'dashboard':
        dashboard()
    elif st.session_state.page == 'add_expense':
        add_expense()
    elif st.session_state.page == 'credits':
        credits_page()
    elif st.session_state.page == 'unexpected':
        unexpected_page()
    elif st.session_state.page == 'upload':
        upload_statement()
    elif st.session_state.page == 'monthly_plan':
        monthly_plan()
    elif st.session_state.page == 'payoff_plan':
        payoff_plan()
    elif st.session_state.page == 'reports':
        reports_page()
    elif st.session_state.page == 'drive_sync':
        google_drive_sync()
    elif st.session_state.page == 'organized':
        st.title("📁 Organized Documents")
        conn = sqlite3.connect('finance.db')
        docs = pd.read_sql_query("SELECT name, folder FROM organized_docs ORDER BY id DESC", conn)
        conn.close()
        if docs.empty:
            st.info("No documents organized yet. Upload a statement or sync from Google Drive.")
        else:
            folders = {}
            for _, row in docs.iterrows():
                folders.setdefault(row["folder"], []).append(row["name"])
            for folder, files in sorted(folders.items(), reverse=True):
                with st.expander(folder):
                    for f in files:
                        st.write(f"• {f}")
        if st.button("← Back", key="org_back"):
            st.session_state.page = 'dashboard'
            st.rerun()
    elif st.session_state.page == 'settings':
        settings_page()
    elif st.session_state.page == 'goals':
        st.title("🎯 Savings Goals")
        conn = sqlite3.connect('finance.db')
        c = conn.cursor()
        c.execute("SELECT name, target, saved FROM savings_goals ORDER BY id DESC LIMIT 1")
        row = c.fetchone()
        current = {"name": row[0] if row else "", "target": row[1] if row else 0.0, "saved": row[2] if row else 0.0}
        with st.form("goal_form"):
            name = st.text_input("Goal name", value=current["name"] or "Down Payment House")
            target = st.number_input("Target amount", value=float(current["target"]), min_value=0.0)
            saved = st.number_input("Amount saved so far", value=float(current["saved"]), min_value=0.0)
            if st.form_submit_button("Save Goal"):
                c.execute("DELETE FROM savings_goals")
                c.execute("INSERT INTO savings_goals (name, target, saved, updated_at) VALUES (?,?,?,?)",
                          (name, target, saved, datetime.now().isoformat()))
                conn.commit()
                st.success("Goal saved")
        conn.close()
        if current["target"] > 0:
            pct = min(current["saved"] / current["target"], 1.0)
            st.progress(pct)
            st.write(f"**{current['name']}:** ${current['saved']:,.0f} / ${current['target']:,.0f}")
        if st.button("← Back", key="goals_back"):
            st.session_state.page = 'dashboard'
            st.rerun()
    elif st.session_state.page == 'mark_paid':
        st.title("✅ Mark as Paid")
        conn = sqlite3.connect('finance.db')
        df = pd.read_sql_query("SELECT id, name, amount, next_due, past_due_status FROM expenses", conn)
        if df.empty:
            st.write("No expenses found.")
        else:
            choice = st.selectbox("Choose expense", df['name'].tolist())
            selected = df[df['name'] == choice].iloc[0]
            st.write(f"Current due: {selected['next_due'] or 'not set'} | Past due: {selected['past_due_status']}")
            if st.button("Mark this one Paid"):
                from datetime import datetime, timedelta
                new_due = (datetime.now() + timedelta(days=30)).strftime("%Y-%m-%d")
                c = conn.cursor()
                c.execute("UPDATE expenses SET next_due=?, past_due_status='No', past_due_amount=0 WHERE id=?",
                          (new_due, int(selected['id'])))
                c.execute("INSERT INTO payment_history (expense_id, expense_name, amount, paid_date, paid_by) VALUES (?,?,?,?,?)",
                          (int(selected['id']), choice, float(selected['amount']), datetime.now().isoformat(), st.session_state.username))
                conn.commit()
                st.success(f"{choice} marked paid. Next due set to {new_due}.")
        # Show recent history
        st.subheader("Recent payments")
        hist = pd.read_sql_query("SELECT id, expense_name, amount, paid_date, paid_by FROM payment_history ORDER BY id DESC LIMIT 20", conn)
        if not hist.empty:
            st.dataframe(hist.drop(columns=["id"]), use_container_width=True)
            to_delete = st.selectbox("Remove a payment", ["—"] + [f"{r['id']} - {r['expense_name']} ({r['paid_date'][:10]})" for _, r in hist.iterrows()])
            if to_delete != "—" and st.button("Delete selected payment"):
                pid = int(to_delete.split(" - ")[0])
                c = conn.cursor()
                c.execute("DELETE FROM payment_history WHERE id=?", (pid,))
                conn.commit()
                st.success("Payment removed")
                st.rerun()
        else:
            st.caption("No payments recorded yet.")
        conn.close()
        if st.button("← Back", key="paid_back"):
            st.session_state.page = 'dashboard'
            st.rerun()
    elif st.session_state.page == 'monthly':
        st.title("💰 Monthly Total")
        conn = sqlite3.connect('finance.db')
        df = pd.read_sql_query("SELECT name, amount, who_paying FROM expenses", conn)
        conn.close()
        st.metric("Total monthly minimums", f"${df['amount'].sum():,.2f}")
        st.dataframe(df, use_container_width=True)
        if st.button("← Back", key="monthly_back"):
            st.session_state.page = 'dashboard'
            st.rerun()
    elif st.session_state.page == 'all_expenses':
        st.title("📋 All Expenses")
        sort_by = st.selectbox("Sort by", ["Name", "Due date", "Amount", "Who is paying", "Balance"])
        order = st.radio("Order", ["Ascending", "Descending"], horizontal=True)
        conn = sqlite3.connect('finance.db')
        df = pd.read_sql_query("SELECT name, amount, next_due, current_balance, category, who_paying FROM expenses", conn)
        conn.close()
        col_map = {"Name": "name", "Due date": "next_due", "Amount": "amount", "Who is paying": "who_paying", "Balance": "current_balance"}
        ascending = order == "Ascending"
        df = df.sort_values(by=col_map[sort_by], ascending=ascending, na_position="last")
        st.dataframe(df, use_container_width=True)
        if st.button("← Back", key="all_back2"):
            st.session_state.page = 'dashboard'
            st.rerun()
    elif st.session_state.page == 'upcoming':
        st.title("📅 Upcoming")
        conn = sqlite3.connect('finance.db')
        df = pd.read_sql_query("SELECT name, next_due, amount, who_paying FROM expenses WHERE next_due != '' ORDER BY next_due", conn)
        conn.close()
        st.dataframe(df, use_container_width=True)
        if st.button("← Back", key="up_back"):
            st.session_state.page = 'dashboard'
            st.rerun()
    elif st.session_state.page == 'reminders':
        st.title("🔔 Reminders")
        st.markdown("Send a reminder when someone is missing an update.")
        st.subheader("Email addresses")
        with st.form("email_form"):
            kim_email = st.text_input("Kim's email")
            atlas_email = st.text_input("Atlas's email")
            if st.form_submit_button("Save Emails"):
                conn = sqlite3.connect('finance.db')
                c = conn.cursor()
                if kim_email:
                    c.execute("INSERT OR REPLACE INTO user_emails (username, email) VALUES (?,?)", ("kim", kim_email))
                if atlas_email:
                    c.execute("INSERT OR REPLACE INTO user_emails (username, email) VALUES (?,?)", ("atlas", atlas_email))
                conn.commit()
                conn.close()
                st.success("Emails saved")
        
        person = st.selectbox("Who needs a reminder?", ["Atlas", "Kim", "Both"])
        method = st.multiselect("How?", ["Email", "Calendar note", "Text (coming soon)"])
        message = st.text_area("Message", value="Please update your latest statements and mark paid items.")
        if st.button("Send Reminder"):
            conn = sqlite3.connect('finance.db')
            c = conn.cursor()
            c.execute('''CREATE TABLE IF NOT EXISTS reminders
                         (id INTEGER PRIMARY KEY, person TEXT, method TEXT, message TEXT, sent_at TEXT)''')
            c.execute("INSERT INTO reminders (person, method, message, sent_at) VALUES (?,?,?,?)",
                      (person, ", ".join(method), message, datetime.now().isoformat()))
            conn.commit()
            conn.close()
            
            if "Email" in method:
                conn = sqlite3.connect('finance.db')
                c = conn.cursor()
                c.execute("SELECT email FROM user_emails WHERE username=?", (person.lower(),))
                row = c.fetchone()
                conn.close()
                to = row[0] if row else ""
                if to:
                    ok, result = send_reminder_email(to, "Family Finance Reminder", message)
                    if ok:
                        st.success("Email sent!")
                    else:
                        st.warning(f"Email not sent: {result}")
                else:
                    st.info("No email saved for this person. Enter it above.")
            else:
                st.success(f"Reminder logged for {person}.")
            if "Calendar note" in method:
                st.info("Calendar invite: share your Google Calendar with the service account email, then we can create events.")
            st.caption("Text needs Twilio. Calendar needs the Calendar API enabled and the calendar shared with the service account.")
        st.subheader("Recent reminders")
        try:
            conn = sqlite3.connect('finance.db')
            rem = pd.read_sql_query("SELECT person, method, message, sent_at FROM reminders ORDER BY id DESC LIMIT 10", conn)
            conn.close()
            if not rem.empty:
                st.dataframe(rem, use_container_width=True)
            else:
                st.caption("No reminders sent yet.")
        except:
            st.caption("No reminders yet.")
        if st.button("← Back", key="rem_back"):
            st.session_state.page = 'dashboard'
            st.rerun()
    else:
        st.write(f"Page '{st.session_state.page}' coming soon.")
        if st.button("← Back to Dashboard", key="fallback_back"):
            st.session_state.page = 'dashboard'
            st.rerun()
