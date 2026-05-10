"""
Lost and Found Management System
Flask Backend — Oracle 11g XE Version
FAST-NUCES | Arshia Azeem (24K-0012), Laiba Javed (24K-0014)
"""

from datetime import date, datetime
from flask import Flask, render_template, request, redirect, url_for, session, flash
import oracledb
import bcrypt
from functools import wraps

app = Flask(__name__)
app.secret_key = 'lafms-fast-nuces-secret-2025'

@app.after_request
def no_cache(response):
    response.headers['Cache-Control'] = 'no-store, no-cache, must-revalidate, max-age=0'
    response.headers['Pragma'] = 'no-cache'
    response.headers['Expires'] = '0'
    return response

# ── ORACLE 11g XE CONNECTION ─────────────────────────────────────
DB_USER     = 'SYSTEM'
DB_PASSWORD = 'fast'
DB_DSN      = "localhost:1521/XE"

try:
    oracledb.init_oracle_client(lib_dir=r"C:\oraclexe\app\oracle\product\11.2.0\server\bin")
except Exception:
    pass


def get_db():
    return oracledb.connect(user=DB_USER, password=DB_PASSWORD, dsn=DB_DSN)


def query(sql, params=None, fetchone=False, fetchall=False, commit=False):
    conn = get_db()
    cur  = conn.cursor()
    cur.execute(sql, params or [])

    result = None
    if fetchone or fetchall:
        cols = [d[0].lower() for d in cur.description]
        if fetchall:
            result = [dict(zip(cols, row)) for row in cur.fetchall()]
        else:
            row = cur.fetchone()
            result = dict(zip(cols, row)) if row else None

    if commit:
        conn.commit()

    cur.close()
    conn.close()
    return result


def count_query(sql, params=None):
    conn = get_db()
    cur  = conn.cursor()
    cur.execute(sql, params or [])
    result = cur.fetchone()[0]
    cur.close()
    conn.close()
    return result


# ── DECORATORS ───────────────────────────────────────────────────
def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'user_id' not in session:
            flash('Please log in first.', 'warning')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated


def admin_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'user_id' not in session:
            return redirect(url_for('login'))
        if session.get('role') != 'admin':
            flash('Admin access required.', 'danger')
            return redirect(url_for('dashboard'))
        return f(*args, **kwargs)
    return decorated


# ════════════════════════════════════════════════════════════════
# AUTH ROUTES
# ════════════════════════════════════════════════════════════════

@app.route('/')
def index():
    return redirect(url_for('dashboard') if 'user_id' in session else url_for('login'))


@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        name     = request.form['full_name'].strip()
        email    = request.form['email'].strip().lower()   # FIX: normalise to lowercase
        stud_id  = request.form['stud_id'].strip()
        role     = request.form['role']
        password = request.form['password']
        confirm  = request.form['confirm_password']

        # ── Validation ───────────────────────────────────────────
        if not all([name, email, stud_id, password, confirm]):
            flash('All fields are required.', 'danger')
            return render_template('register.html')
        if '@' not in email:
            flash('Enter a valid email address.', 'danger')
            return render_template('register.html')
        if len(password) < 6:
            flash('Password must be at least 6 characters.', 'danger')
            return render_template('register.html')
        if password != confirm:
            flash('Passwords do not match.', 'danger')
            return render_template('register.html')
        if role not in ('student', 'staff', 'visitor', 'admin'):
            flash('Invalid role selected.', 'danger')
            return render_template('register.html')

        # ── Duplicate checks ─────────────────────────────────────
        # FIX: wrap both checks in try/except so an Oracle error
        # never silently bypasses them and falls through to INSERT
        try:
            if query("SELECT user_id FROM users WHERE LOWER(email) = :1",
                     [email], fetchone=True):
                flash('Email already registered.', 'danger')
                return render_template('register.html')

            if query("SELECT user_id FROM users WHERE stud_id = :1",
                     [stud_id], fetchone=True):
                flash('Student ID already registered.', 'danger')
                return render_template('register.html')

            hashed = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
            query(
                "INSERT INTO users (user_id,full_name,email,stud_id,pass_hash,role) "
                "VALUES (sq_users.nextval,:1,:2,:3,:4,:5)",
                [name, email, stud_id, hashed, role], commit=True
            )
            flash('Account created! Please log in.', 'success')
            return redirect(url_for('login'))

        except Exception as e:
            # FIX: catch Oracle unique-constraint violations as a last safety net
            err = str(e).upper()
            if 'EMAIL' in err or 'SYS_C' in err:
                flash('Email already registered.', 'danger')
            elif 'STUD_ID' in err:
                flash('Student ID already registered.', 'danger')
            else:
                flash('Registration failed. Please try again.', 'danger')
            return render_template('register.html')

    return render_template('register.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email    = request.form['email'].strip().lower()   # FIX: normalise to lowercase
        password = request.form['password']

        if not email or not password:
            flash('Please fill in all fields.', 'danger')
            return render_template('login.html')

        user = query(
            "SELECT user_id, full_name, email, stud_id, role, is_active, "
            "CAST(pass_hash AS VARCHAR2(255)) AS pass_hash "
            "FROM users WHERE LOWER(email) = :1 AND is_active = 1",
            [email], fetchone=True
        )

        if user and bcrypt.checkpw(password.encode('utf-8'), user['pass_hash'].encode('utf-8')):
            session['user_id']   = user['user_id']
            session['full_name'] = user['full_name']
            session['role']      = user['role']
            session['email']     = user['email']
            flash(f"Welcome back, {user['full_name']}!", 'success')
            return redirect(url_for('dashboard'))
        else:
            flash('Invalid email or password.', 'danger')

    return render_template('login.html')


@app.route('/logout')
def logout():
    session.clear()
    flash('You have been logged out.', 'info')
    return redirect(url_for('login'))


# ════════════════════════════════════════════════════════════════
# DASHBOARD
# ════════════════════════════════════════════════════════════════

@app.route('/dashboard')
@login_required
def dashboard():
    total    = count_query("SELECT COUNT(*) FROM items")
    lost     = count_query("SELECT COUNT(*) FROM items WHERE item_type='lost'")
    found    = count_query("SELECT COUNT(*) FROM items WHERE item_type='found'")
    resolved = count_query("SELECT COUNT(*) FROM items WHERE status='resolved'")

    recent_items = query("""
        SELECT * FROM (
            SELECT i.item_id, i.item_type, i.item_name, i.status,
                   i.date_lost AS date_occurred,
                   CAST(i.descr AS VARCHAR2(500)) AS descr,
                   c.cat_name AS category_name,
                   l.building || ', ' || l.area AS location,
                   u.full_name AS reporter
            FROM items i
            JOIN categories c ON i.cat_id = c.cat_id
            JOIN locations  l ON i.loc_id = l.loc_id
            JOIN users      u ON i.user_id = u.user_id
            WHERE i.status = 'active'
            ORDER BY i.created_at DESC
        ) WHERE ROWNUM <= 8
    """, fetchall=True)

    notif_count = count_query(
        "SELECT COUNT(*) FROM notifications WHERE user_id = :1 AND is_read = 0",
        [session['user_id']]
    )

    return render_template('dashboard.html',
        total=total, lost=lost, found=found, resolved=resolved,
        recent_items=recent_items or [], notif_count=notif_count)


# ════════════════════════════════════════════════════════════════
# BROWSE
# ════════════════════════════════════════════════════════════════

@app.route('/browse')
@login_required
def browse():
    q        = request.args.get('q', '').strip()
    itype    = request.args.get('type', '')
    category = request.args.get('category', '')

    sql = """
        SELECT i.item_id, i.item_type, i.item_name, i.status,
               i.date_lost AS date_occurred,
               CAST(i.descr AS VARCHAR2(500)) AS descr,
               c.cat_name AS category_name,
               l.building || ', ' || l.area AS location,
               u.full_name AS reporter
        FROM items i
        JOIN categories c ON i.cat_id = c.cat_id
        JOIN locations  l ON i.loc_id = l.loc_id
        JOIN users      u ON i.user_id = u.user_id
        WHERE i.status = 'active'
    """
    params = {}

    if q:
        sql += """ AND (LOWER(i.item_name) LIKE :kw
                     OR LOWER(i.descr) LIKE :kw
                     OR LOWER(l.building) LIKE :kw
                     OR LOWER(l.area) LIKE :kw)"""
        params['kw'] = f'%{q.lower()}%'
    if itype in ('lost', 'found'):
        sql += " AND i.item_type = :tp"
        params['tp'] = itype
    if category:
        sql += " AND c.cat_name = :cat"
        params['cat'] = category

    sql += " ORDER BY i.created_at DESC"

    conn = get_db()
    cur  = conn.cursor()
    cur.execute(sql, params)
    cols  = [d[0].lower() for d in cur.description]
    items = [dict(zip(cols, row)) for row in cur.fetchall()]
    cur.close()
    conn.close()

    cats_raw   = query("SELECT cat_name FROM categories ORDER BY cat_name", fetchall=True)
    categories = [r['cat_name'] for r in cats_raw] if cats_raw else []

    return render_template('browse.html', items=items, categories=categories,
                           q=q, itype=itype, category=category)


# ════════════════════════════════════════════════════════════════
# ITEM DETAIL
# ════════════════════════════════════════════════════════════════

@app.route('/item/<int:item_id>')
@login_required
def item_detail(item_id):
    item = query("""
        SELECT i.item_id, i.item_type, i.item_name, i.status,
               i.date_lost AS date_occurred,
               CAST(i.descr AS VARCHAR2(500)) AS descr,
               i.user_id,
               c.cat_name AS category_name,
               l.building || ', ' || l.area ||
                   CASE WHEN l.floor IS NOT NULL THEN ', Floor ' || l.floor ELSE '' END AS location,
               u.full_name AS reporter, u.email AS reporter_email
        FROM items i
        JOIN categories c ON i.cat_id = c.cat_id
        JOIN locations  l ON i.loc_id = l.loc_id
        JOIN users      u ON i.user_id = u.user_id
        WHERE i.item_id = :1
    """, [item_id], fetchone=True)

    if not item:
        flash('Item not found.', 'danger')
        return redirect(url_for('browse'))

    my_claim = query(
        "SELECT claim_id, status FROM claims WHERE item_id = :1 AND claimer_id = :2",
        [item_id, session['user_id']], fetchone=True
    )

    return render_template('item_detail.html', item=item, my_claim=my_claim)


# ════════════════════════════════════════════════════════════════
# REPORT ITEM
# ════════════════════════════════════════════════════════════════

@app.route('/report', methods=['GET', 'POST'])
@login_required
def report_item():
    if request.method == 'POST':
        name     = request.form['item_name'].strip()
        itype    = request.form['item_type']
        cat_id   = request.form['cat_id']
        loc_id   = request.form['loc_id']
        date_occ = request.form['date_lost']
        desc     = request.form['description'].strip()

        # FIX: validate itype is one of the allowed values
        if not all([name, itype, cat_id, loc_id, date_occ]):
            flash('Please fill in all required fields.', 'danger')
        elif itype not in ('lost', 'found'):
            flash('Invalid item type.', 'danger')
        else:
            try:
                date_obj = datetime.strptime(date_occ, '%Y-%m-%d').date()
                # FIX: future date guard
                if date_obj > date.today():
                    flash('Date cannot be in the future.', 'danger')
                    categories = query("SELECT cat_id, cat_name FROM categories ORDER BY cat_name", fetchall=True)
                    locations  = query("SELECT loc_id, building || ' - ' || area AS label FROM locations ORDER BY building, area", fetchall=True)
                    return render_template('report.html', categories=categories or [], locations=locations or [])

                query(
                    "INSERT INTO items "
                    "(item_id,user_id,cat_id,loc_id,item_type,item_name,descr,date_lost,status) "
                    "VALUES (sq_items.nextval,:1,:2,:3,:4,:5,:6,:7,'active')",
                    [session['user_id'], int(cat_id), int(loc_id), itype, name, desc, date_obj],
                    commit=True
                )
                flash('Item reported successfully!', 'success')
                return redirect(url_for('my_reports'))
            except Exception as e:
                flash('Failed to submit report. Please try again.', 'danger')

    categories = query("SELECT cat_id, cat_name FROM categories ORDER BY cat_name", fetchall=True)
    locations  = query("SELECT loc_id, building || ' - ' || area AS label FROM locations ORDER BY building, area", fetchall=True)
    return render_template('report.html',
                           categories=categories or [],
                           locations=locations or [])


# ════════════════════════════════════════════════════════════════
# MY REPORTS
# ════════════════════════════════════════════════════════════════

@app.route('/my-reports')
@login_required
def my_reports():
    items = query("""
        SELECT i.item_id, i.item_type, i.item_name, i.status,
               i.date_lost AS date_occurred, c.cat_name AS category_name,
               l.building || ', ' || l.area AS location,
               (SELECT COUNT(*) FROM claims cl WHERE cl.item_id = i.item_id) AS claim_count
        FROM items i
        JOIN categories c ON i.cat_id = c.cat_id
        JOIN locations  l ON i.loc_id = l.loc_id
        WHERE i.user_id = :1
        ORDER BY i.created_at DESC
    """, [session['user_id']], fetchall=True)
    return render_template('my_reports.html', items=items or [])


# ════════════════════════════════════════════════════════════════
# EDIT ITEM
# ════════════════════════════════════════════════════════════════

@app.route('/item/<int:item_id>/edit', methods=['GET', 'POST'])
@login_required
def edit_item(item_id):
    item = query("""
        SELECT i.item_id, i.item_type, i.item_name, i.status,
               i.cat_id, i.loc_id,
               i.date_lost AS date_occurred,
               CAST(i.descr AS VARCHAR2(500)) AS descr,
               c.cat_name AS category_name,
               l.building || ', ' || l.area AS location
        FROM items i
        JOIN categories c ON i.cat_id = c.cat_id
        JOIN locations  l ON i.loc_id = l.loc_id
        WHERE i.item_id = :1 AND i.user_id = :2
    """, [item_id, session['user_id']], fetchone=True)

    if not item:
        flash('Item not found or permission denied.', 'danger')
        return redirect(url_for('my_reports'))

    if item['status'] != 'active':
        flash('Only active items can be edited.', 'warning')
        return redirect(url_for('my_reports'))

    if request.method == 'POST':
        name     = request.form['item_name'].strip()
        cat_id   = request.form['cat_id']
        loc_id   = request.form['loc_id']
        date_occ = request.form['date_lost']
        desc     = request.form['description'].strip()

        if not all([name, cat_id, loc_id, date_occ]):
            flash('Please fill in all required fields.', 'danger')
        else:
            try:
                date_obj = datetime.strptime(date_occ, '%Y-%m-%d').date()
                # FIX: future date guard
                if date_obj > date.today():
                    flash('Date cannot be in the future.', 'danger')
                else:
                    query(
                        """UPDATE items
                           SET item_name=:1, cat_id=:2, loc_id=:3, date_lost=:4, descr=:5
                           WHERE item_id=:6 AND user_id=:7""",
                        [name, int(cat_id), int(loc_id), date_obj, desc,
                         item_id, session['user_id']],
                        commit=True
                    )
                    flash('Report updated successfully!', 'success')
                    return redirect(url_for('my_reports'))
            except Exception as e:
                flash('Failed to update report. Please try again.', 'danger')

    categories = query("SELECT cat_id, cat_name FROM categories ORDER BY cat_name", fetchall=True)
    locations  = query(
        "SELECT loc_id, building || ' - ' || area AS label FROM locations ORDER BY building, area",
        fetchall=True
    )
    return render_template('edit_item.html',
                           item=item,
                           categories=categories or [],
                           locations=locations or [])


# ════════════════════════════════════════════════════════════════
# DELETE ITEM
# ════════════════════════════════════════════════════════════════

@app.route('/item/<int:item_id>/delete', methods=['POST'])
@login_required
def delete_item(item_id):
    item = query(
        "SELECT item_id, status FROM items WHERE item_id=:1 AND user_id=:2",
        [item_id, session['user_id']], fetchone=True
    )
    if not item:
        flash('Item not found or permission denied.', 'danger')
        return redirect(url_for('my_reports'))

    if item['status'] == 'claimed':
        flash('Cannot delete an item with a pending claim. Wait for admin review.', 'warning')
        return redirect(url_for('my_reports'))

    try:
        query("DELETE FROM notifications WHERE item_id=:1", [item_id], commit=True)
        query("DELETE FROM claims WHERE item_id=:1", [item_id], commit=True)
        query("DELETE FROM items WHERE item_id=:1 AND user_id=:2",
              [item_id, session['user_id']], commit=True)
        flash('Report deleted successfully.', 'info')
    except Exception as e:
        flash('Failed to delete report. Please try again.', 'danger')

    return redirect(url_for('my_reports'))


# ════════════════════════════════════════════════════════════════
# TOGGLE STATUS
# Handles: active → resolved, resolved → active, expired → active
# ════════════════════════════════════════════════════════════════

@app.route('/item/<int:item_id>/toggle-status', methods=['POST'])
@login_required
def toggle_status(item_id):
    item = query(
        "SELECT status FROM items WHERE item_id=:1 AND user_id=:2",
        [item_id, session['user_id']], fetchone=True
    )
    if not item:
        flash('Item not found or permission denied.', 'danger')
        return redirect(url_for('my_reports'))

    current = item['status']

    if current == 'active':
        query(
            "UPDATE items SET status='resolved' WHERE item_id=:1 AND user_id=:2",
            [item_id, session['user_id']], commit=True
        )
        flash('Item marked as resolved. ✅', 'success')

    elif current in ('resolved', 'expired'):
        # Reset date_lost to today so trg_expire doesn't immediately re-expire
        query(
            """UPDATE items SET status='active', date_lost=:1
               WHERE item_id=:2 AND user_id=:3""",
            [date.today(), item_id, session['user_id']], commit=True
        )
        flash('Item is active again and visible on the board.', 'success')

    else:
        flash('Cannot change status while a claim is pending admin review.', 'warning')

    return redirect(url_for('my_reports'))


# ════════════════════════════════════════════════════════════════
# RESOLVE LOST (banner prompt after admin accepts a claim)
# ════════════════════════════════════════════════════════════════

@app.route('/item/<int:item_id>/resolve-lost', methods=['POST'])
@login_required
def resolve_lost(item_id):
    action = request.form.get('action')

    if action == 'yes':
        query(
            "UPDATE items SET status='resolved' WHERE item_id=:1 AND user_id=:2",
            [item_id, session['user_id']], commit=True
        )
        flash('Great! Your lost item has been marked as resolved. 🎉', 'success')
    else:
        # Reset date_lost so trg_expire treats the item as fresh
        query(
            """UPDATE items SET status='active', date_lost=:1
               WHERE item_id=:2 AND user_id=:3""",
            [date.today(), item_id, session['user_id']], commit=True
        )
        flash('Got it — your report stays active.', 'info')

    session.pop('resolve_lost_item_id', None)
    session.pop('resolve_lost_item_name', None)
    return redirect(url_for('my_reports'))


# ════════════════════════════════════════════════════════════════
# CLAIMS
# ════════════════════════════════════════════════════════════════

@app.route('/item/<int:item_id>/claim', methods=['POST'])
@login_required
def submit_claim(item_id):
    reason = request.form['reason'].strip()
    if not reason:
        flash('Please provide a reason.', 'danger')
        return redirect(url_for('item_detail', item_id=item_id))
    try:
        conn = get_db()
        cur  = conn.cursor()
        result_var = cur.var(oracledb.STRING)
        cur.callproc('sp_claim', [item_id, session['user_id'], reason, result_var])
        conn.commit()
        cur.close()
        conn.close()
        result = result_var.getvalue()

        # FIX: lowercase comparison — procedure returns 'error: ...' not 'ERROR'
        if result and result.lower().startswith('error'):
            flash(result, 'danger')
        else:
            flash('Claim submitted! The reporter has been notified.', 'success')
    except Exception as e:
        flash(str(e), 'danger')
    return redirect(url_for('item_detail', item_id=item_id))


# ════════════════════════════════════════════════════════════════
# MARK COLLECTED
# ════════════════════════════════════════════════════════════════

@app.route('/item/<int:item_id>/collected', methods=['POST'])
@login_required
def mark_collected(item_id):
    claim = query(
        "SELECT claim_id FROM claims WHERE item_id=:1 AND claimer_id=:2 AND status='accepted'",
        [item_id, session['user_id']], fetchone=True
    )
    if not claim:
        flash('No accepted claim found for this item.', 'danger')
        return redirect(url_for('item_detail', item_id=item_id))

    try:
        query("UPDATE items SET status='resolved' WHERE item_id=:1", [item_id], commit=True)

        item = query(
            "SELECT user_id, item_name, loc_id FROM items WHERE item_id=:1",
            [item_id], fetchone=True
        )
        if item:
            loc = query(
                "SELECT building || ', ' || area AS loc FROM locations WHERE loc_id=:1",
                [item['loc_id']], fetchone=True
            )
            loc_str = loc['loc'] if loc else 'the campus'
            query(
                """INSERT INTO notifications (notif_id, user_id, item_id, notif_type, message)
                   VALUES (sq_notifs.nextval, :1, :2, 'item_resolved', :3)""",
                [item['user_id'], item_id,
                 f"{session['full_name']} has collected the item from {loc_str}. Thank you!"],
                commit=True
            )
        flash('You have confirmed collection! The item is now fully resolved. 🎉', 'success')
    except Exception as e:
        flash('Failed to confirm collection. Please try again.', 'danger')

    return redirect(url_for('my_reports'))


# ════════════════════════════════════════════════════════════════
# NOTIFICATIONS
# ════════════════════════════════════════════════════════════════

@app.route('/notifications')
@login_required
def notifications():
    notifs = query("""
        SELECT n.notif_id, n.notif_type,
               CAST(n.message AS VARCHAR2(500)) AS message,
               n.is_read, n.created_at, i.item_name
        FROM notifications n
        LEFT JOIN items i ON n.item_id = i.item_id
        WHERE n.user_id = :1
        ORDER BY n.created_at DESC
    """, [session['user_id']], fetchall=True)
    query("UPDATE notifications SET is_read=1 WHERE user_id=:1",
          [session['user_id']], commit=True)
    return render_template('notifications.html', notifs=notifs or [])


# ════════════════════════════════════════════════════════════════
# ADMIN PANEL
# ════════════════════════════════════════════════════════════════

@app.route('/admin')
@admin_required
def admin_dashboard():
    user_count     = count_query("SELECT COUNT(*) FROM users")
    item_count     = count_query("SELECT COUNT(*) FROM items")
    pending_claims = count_query("SELECT COUNT(*) FROM claims WHERE status='pending'")
    resolved       = count_query("SELECT COUNT(*) FROM items WHERE status='resolved'")

    items = query("""
        SELECT * FROM (
            SELECT i.item_id, i.item_type, i.item_name, i.status,
                   c.cat_name AS category_name,
                   u.full_name AS reporter,
                   i.created_at
            FROM items i
            JOIN categories c ON i.cat_id = c.cat_id
            JOIN users      u ON i.user_id = u.user_id
            ORDER BY i.created_at DESC
        ) WHERE ROWNUM <= 20
    """, fetchall=True)

    claims = query("""
        SELECT cl.claim_id, CAST(cl.reason AS VARCHAR2(500)) AS reason, cl.created_at,
               i.item_name, u_c.full_name AS claimant, u_r.full_name AS reporter
        FROM claims cl
        JOIN items i   ON cl.item_id    = i.item_id
        JOIN users u_c ON cl.claimer_id = u_c.user_id
        JOIN users u_r ON i.user_id     = u_r.user_id
        WHERE cl.status = 'pending'
    """, fetchall=True)

    users = query("""
        SELECT user_id, full_name, email, role, is_active, created_at
        FROM users ORDER BY created_at DESC
    """, fetchall=True)

    logs = query("""
        SELECT * FROM (
            SELECT al.log_id, al.action AS action_type, al.tbl_name AS table_name,
                   al.rec_id AS record_id,
                   CAST(al.descr AS VARCHAR2(500)) AS descr,
                   al.done_at AS performed_at,
                   NVL(u.full_name, 'System') AS performed_by
            FROM audit_log al
            LEFT JOIN users u ON al.user_id = u.user_id
            ORDER BY al.done_at DESC
        ) WHERE ROWNUM <= 20
    """, fetchall=True)

    return render_template('admin.html',
        user_count=user_count, item_count=item_count,
        pending_claims=pending_claims, resolved=resolved,
        items=items or [], claims=claims or [],
        users=users or [], logs=logs or [])


@app.route('/admin/claim/<int:claim_id>/<decision>', methods=['POST'])
@admin_required
def resolve_claim(claim_id, decision):
    if decision not in ('accepted', 'rejected'):
        flash('Invalid decision.', 'danger')
        return redirect(url_for('admin_dashboard'))
    try:
        conn = get_db()
        cur  = conn.cursor()

        # Step 1: fetch context before calling sp_resolve
        cur.execute("""
            SELECT cl.claimer_id, i.item_id, i.item_name, i.loc_id, i.cat_id,
                   l.building || ', ' || l.area AS location
            FROM claims cl
            JOIN items i     ON cl.item_id = i.item_id
            JOIN locations l ON i.loc_id   = l.loc_id
            WHERE cl.claim_id = :1
        """, [claim_id])
        row = cur.fetchone()

        # Step 2: call stored procedure
        result_var = cur.var(oracledb.STRING)
        cur.callproc('sp_resolve', [claim_id, session['user_id'], decision, result_var])
        conn.commit()

        # Step 3: Python-side extras
        if row:
            claimer_id    = row[0]
            found_item_id = row[1]
            item_name     = row[2]
            loc_id        = row[3]
            cat_id        = row[4]
            location      = row[5]

            if decision == 'accepted':
                # Richer collection notification with location detail
                cur.execute("""
                    INSERT INTO notifications (notif_id, user_id, item_id, notif_type, message)
                    VALUES (sq_notifs.nextval, :1, :2, 'claim_accepted', :3)
                """, [claimer_id, found_item_id,
                      f"Please collect '{item_name}' from {location}."])

                # Check if claimer has a matching lost item — prompt to close it
                cur.execute("""
                    SELECT item_id, item_name FROM items
                    WHERE user_id = :1
                      AND item_type = 'lost'
                      AND status IN ('active', 'claimed')
                      AND cat_id = :2
                      AND ROWNUM = 1
                """, [claimer_id, cat_id])
                lost = cur.fetchone()
                if lost:
                    session['resolve_lost_item_id']   = lost[0]
                    session['resolve_lost_item_name'] = str(lost[1]) if lost[1] else ''

            else:
                # sp_resolve already reset status to active; reset date_lost too
                cur.execute(
                    "UPDATE items SET date_lost = :1 WHERE item_id = :2",
                    [date.today(), found_item_id]
                )

            conn.commit()

        cur.close()
        conn.close()
        flash(f'Claim {decision} successfully.', 'success')
    except Exception as e:
        flash(str(e), 'danger')
    return redirect(url_for('admin_dashboard'))


@app.route('/admin/item/<int:item_id>/delete', methods=['POST'])
@admin_required
def admin_delete_item(item_id):
    item = query("SELECT item_name FROM items WHERE item_id=:1", [item_id], fetchone=True)
    if item:
        try:
            query("DELETE FROM items WHERE item_id=:1", [item_id], commit=True)
            flash('Item deleted.', 'info')
        except Exception as e:
            flash('Failed to delete item.', 'danger')
    else:
        flash('Item not found.', 'danger')
    return redirect(url_for('admin_dashboard'))


@app.route('/admin/user/<int:user_id>/toggle', methods=['POST'])
@admin_required
def toggle_user(user_id):
    # FIX: prevent admin from disabling their own account
    if user_id == session['user_id']:
        flash('You cannot disable your own account.', 'danger')
        return redirect(url_for('admin_dashboard'))
    try:
        query("UPDATE users SET is_active = 1 - is_active WHERE user_id=:1",
              [user_id], commit=True)
        flash('User status updated.', 'info')
    except Exception as e:
        flash('Failed to update user status.', 'danger')
    return redirect(url_for('admin_dashboard'))


# ════════════════════════════════════════════════════════════════
# TEST ROUTE
# ════════════════════════════════════════════════════════════════

@app.route('/test')
def test():
    try:
        conn = get_db()
        cur  = conn.cursor()
        cur.execute("SELECT COUNT(*) FROM users")
        count = cur.fetchone()[0]
        cur.close()
        conn.close()
        return f"<h2 style='color:green'>Connected! Users: {count}</h2>"
    except Exception as e:
        return f"<h2 style='color:red'>Error: {str(e)}</h2>"


if __name__ == '__main__':
    app.run(debug=True, port=5000)