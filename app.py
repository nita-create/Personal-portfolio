import os
from flask import Flask, render_template, request, redirect, jsonify, send_from_directory, url_for
import mysql.connector
from mysql.connector import Error

app = Flask(__name__)

# ============================================
# Database Configuration
# ============================================
DB_CONFIG = {
    'host': 'localhost',
    'user': 'root',
    'password': '',
    'database': 'portfolio_db'
}

# Initialize database connection
try:
    db = mysql.connector.connect(**DB_CONFIG)
    # default global cursor for simple selects (dictionary results)
    cursor = db.cursor(dictionary=True)
    print("[SUCCESS] Database connected successfully")
except Error as e:
    print(f"[ERROR] Database connection error: {e}")
    # re-raise so user notices in development
    raise

# ============================================
# Ensure created_at columns exist (auto-fix)
# ============================================
def ensure_created_at_columns():
    """Check common tables for a created_at column and add it if missing."""
    tables_to_check = ['projects', 'skills', 'contact_messages', 'home_info', 'contact_info']
    for table in tables_to_check:
        try:
            with db.cursor() as c:
                # NOTE: mysql.connector cursors don't officially support 'with' in older versions.
                # In case of AttributeError, fallback to manual open/close below.
                pass
        except Exception:
            # fallback: manual cursor usage
            pass

        # Use manual cursor for compatibility
        c = db.cursor()
        try:
            sql_check = """
                SELECT COUNT(*) as cnt
                FROM information_schema.COLUMNS
                WHERE TABLE_SCHEMA = %s AND TABLE_NAME = %s AND COLUMN_NAME = 'created_at'
            """
            c.execute(sql_check, (DB_CONFIG['database'], table))
            res = c.fetchone()
            has_column = res[0] if res else 0

            if not has_column:
                try:
                    alter_sql = f"ALTER TABLE `{table}` ADD COLUMN created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP"
                    c.execute(alter_sql)
                    db.commit()
                    print(f"[INFO] Added created_at to `{table}`")
                except Error as e:
                    # If table doesn't exist or other error, print and continue
                    print(f"[WARN] Could not add created_at to `{table}`: {e}")
            else:
                # exists
                pass
        except Error as e:
            print(f"[WARN] Could not check columns for table `{table}`: {e}")
        finally:
            c.close()

# Run the ensure step at startup
ensure_created_at_columns()

# ============================================
# Helper Functions
# ============================================
def get_home_info():
    """Fetch home/about information"""
    cur = db.cursor(dictionary=True)
    try:
        cur.execute("SELECT * FROM home_info LIMIT 1")
        return cur.fetchone()
    finally:
        cur.close()

def get_all_projects():
    """Fetch all projects"""
    cur = db.cursor(dictionary=True)
    try:
        cur.execute("SELECT * FROM projects")
        return cur.fetchall()
    finally:
        cur.close()

def get_all_skills():
    """Fetch all skills ordered by ID"""
    cur = db.cursor(dictionary=True)
    try:
        cur.execute("SELECT * FROM skills ORDER BY skill_id")
        return cur.fetchall()
    finally:
        cur.close()

# ============================================
# Static Files
# ============================================
@app.route('/favicon.ico')
def favicon():
    return send_from_directory(os.path.join(app.root_path, 'static', 'favicon'),
                             'favicon.ico', mimetype='image/vnd.microsoft.icon')

@app.route('/favicon-<size>.png')
def favicon_size(size):
    return send_from_directory(os.path.join(app.root_path, 'static', 'favicon'),
                             f'favicon-{size}.png', mimetype='image/png')

# ============================================
# Public Routes
# ============================================
@app.route('/')
def index():
    """Home page - Modern multi-page layout"""
    home_info = get_home_info()
    return render_template('home.html', home=home_info)

@app.route('/projects')
def projects_page():
    """Projects page"""
    projects_list = get_all_projects()
    return render_template('projects.html', projects=projects_list)

@app.route('/skills')
def skills_page():
    """Skills page"""
    skills_list = get_all_skills()
    return render_template('skills.html', skills=skills_list)

@app.route('/about')
def about_page():
    """About page"""
    home_info = get_home_info()
    return render_template('about.html', home=home_info)

@app.route('/contact', methods=['GET', 'POST'])
def contact_page():
    """Contact page and form submission"""
    if request.method == 'POST':
        try:
            name = request.form.get('name')
            email = request.form.get('email')
            subject = request.form.get('subject', '')
            message = request.form.get('message')

            # Validate required fields
            if not all([name, email, message]):
                return jsonify({'error': 'Missing required fields'}), 400

            # Insert into database using a local cursor
            c = db.cursor()
            try:
                query = """
                    INSERT INTO contact_messages (name, email, subject, message)
                    VALUES (%s, %s, %s, %s)
                """
                c.execute(query, (name, email, subject, message))
                db.commit()
            finally:
                c.close()

            return redirect(url_for('contact_page', success='true'))

        except mysql.connector.Error as e:
            db.rollback()
            error_msg = ""
            err_str = str(e)
            if "Duplicate entry" in err_str:
                error_msg = "This email has already been used. Please use a different email address."
            elif "Data too long" in err_str:
                error_msg = "One or more fields exceed the maximum allowed length."
            else:
                error_msg = "An error occurred while processing your request. Please try again later."
            print(f"Database error: {err_str}")
            return redirect(url_for('contact_page', error=error_msg))
        except Exception as e:
            print(f"Unexpected error: {str(e)}")
            return redirect(url_for('contact_page', error='An unexpected error occurred. Please try again later.'))

    # For GET requests, just render the template
    return render_template('contact.html')

# ============================================
# Admin Routes
# ============================================
@app.route('/admin/home', methods=['GET', 'POST'])
def admin_home():
    """Admin - Manage home information"""
    if request.method == 'POST':
        name = request.form.get('name', '')
        role = request.form.get('role', '')
        banner = request.form.get('banner', '')
        about_me = request.form.get('about_me', '')

        c = db.cursor()
        try:
            c.execute("""
                UPDATE home_info 
                SET name=%s, role=%s, banner_image=%s, about_me=%s
                WHERE id=1
            """, (name, role, banner, about_me))
            db.commit()
        finally:
            c.close()
        return redirect('/admin/home')

    # gather data for the dashboard template
    home_data = get_home_info()
    projects_list = get_all_projects()
    skills_list = get_all_skills()

    # recent messages (show latest 5) - prefer created_at but fallback to id if needed
    c = db.cursor(dictionary=True)
    try:
        try:
            c.execute("SELECT * FROM contact_messages ORDER BY created_at DESC LIMIT 5")
            messages = c.fetchall()
        except mysql.connector.Error:
            # fallback if created_at doesn't exist
            c.execute("SELECT * FROM contact_messages ORDER BY id DESC LIMIT 5")
            messages = c.fetchall()
    finally:
        c.close()

    # compute last update time from multiple tables (use created_at if available)
    last_dates = []

    def safe_max_date(table):
        cur = db.cursor(dictionary=True)
        try:
            try:
                cur.execute(f"SELECT MAX(created_at) as m FROM {table}")
                r = cur.fetchone()
                return r.get('m') if r and r.get('m') else None
            except mysql.connector.Error:
                return None
        finally:
            cur.close()

    for t in ('projects', 'skills', 'contact_messages'):
        d = safe_max_date(t)
        if d:
            last_dates.append(d)

    # home_info created_at
    cur = db.cursor(dictionary=True)
    try:
        try:
            cur.execute("SELECT created_at as m FROM home_info WHERE id=1")
            r = cur.fetchone()
            if r and r.get('m'):
                last_dates.append(r.get('m'))
        except mysql.connector.Error:
            pass
    finally:
        cur.close()

    last_update = max(last_dates) if last_dates else None

    # build a small recent_updates list (projects + messages) sorted by date (fallback to id)
    recent_updates = []

    cur = db.cursor(dictionary=True)
    try:
        try:
            cur.execute("SELECT id, title, description, created_at FROM projects ORDER BY created_at DESC LIMIT 5")
            recent_projects = cur.fetchall()
            for p in recent_projects:
                recent_updates.append({
                    'title': p.get('title'),
                    'description': p.get('description') or '',
                    'date': p.get('created_at')
                })
        except mysql.connector.Error:
            # fallback to order by id if created_at missing
            cur.execute("SELECT id, title, description FROM projects ORDER BY id DESC LIMIT 5")
            recent_projects = cur.fetchall()
            for p in recent_projects:
                recent_updates.append({
                    'title': p.get('title'),
                    'description': p.get('description') or '',
                    'date': None
                })
    finally:
        cur.close()

    for m in messages:
        recent_updates.append({
            'title': f"Message from {m.get('name')}",
            'description': (m.get('message') or '')[:200],
            'date': m.get('created_at') if m.get('created_at') else None
        })

    # sort by date if present, otherwise leave order (None values go last)
    recent_updates = sorted(recent_updates, key=lambda x: x['date'] or '', reverse=True)[:5]

    return render_template('admin_home.html', info=home_data, projects=projects_list, skills=skills_list, messages=messages, recent_updates=recent_updates, last_update=last_update)

@app.route('/admin/projects', methods=['GET', 'POST'])
def admin_projects():
    """Admin - Manage projects (add, update, delete)"""
    if request.method == 'POST' and 'action' in request.form:
        action = request.form['action']

        if action == 'add':
            title = request.form.get('title', '')
            description = request.form.get('description', '')
            image = request.form.get('image', '')
            c = db.cursor()
            try:
                c.execute(
                    "INSERT INTO projects (title, description, image) VALUES (%s, %s, %s)",
                    (title, description, image)
                )
                db.commit()
            finally:
                c.close()

        elif action == 'update':
            project_id = request.form.get('id')
            title = request.form.get('title', '')
            description = request.form.get('description', '')
            image = request.form.get('image', '')
            c = db.cursor()
            try:
                c.execute(
                    "UPDATE projects SET title=%s, description=%s, image=%s WHERE id=%s",
                    (title, description, image, project_id)
                )
                db.commit()
            finally:
                c.close()

        elif action == 'delete':
            project_id = request.form.get('id')
            c = db.cursor()
            try:
                c.execute("DELETE FROM projects WHERE id=%s", (project_id,))
                db.commit()
            finally:
                c.close()

        return redirect('/admin/projects')

    projects_list = get_all_projects()
    return render_template('admin_projects.html', projects=projects_list)

@app.route('/admin/skills', methods=['GET', 'POST'])
def admin_skills():
    """Admin - Manage skills"""
    if request.method == 'POST':
        skill_name = request.form.get('skill_name', '')
        proficiency = request.form.get('proficiency', '')
        c = db.cursor()
        try:
            c.execute(
                "INSERT INTO skills (skill_name, proficiency) VALUES (%s, %s)",
                (skill_name, proficiency)
            )
            db.commit()
        finally:
            c.close()
        return redirect('/admin/skills')

    skills_list = get_all_skills()
    return render_template('admin_skills.html', skills=skills_list)

@app.route('/admin/skills/delete/<int:skill_id>', methods=['POST'])
def delete_skill(skill_id):
    c = db.cursor()
    try:
        c.execute("DELETE FROM skills WHERE skill_id = %s", (skill_id,))
        db.commit()
    finally:
        c.close()
    return redirect('/admin/skills')

@app.route('/admin/about_me', methods=['GET', 'POST'])
def admin_about_me():
    """Admin - Manage about me section"""
    if request.method == 'POST':
        about_me = request.form.get('about_me', '')
        c = db.cursor()
        try:
            c.execute("UPDATE home_info SET about_me=%s WHERE id=1", (about_me,))
            db.commit()
        finally:
            c.close()
        return redirect('/admin/about_me')

    home_data = get_home_info()
    return render_template('admin_about_me.html', info=home_data)

# ============================================
# API Endpoints
# ============================================
@app.route('/api/home')
def api_home():
    """API - Get home information"""
    return jsonify(get_home_info())

@app.route('/api/projects')
def api_projects():
    """API - Get all projects"""
    return jsonify(get_all_projects())

@app.route('/api/skills')
def api_skills():
    """API - Get all skills"""
    return jsonify(get_all_skills())

# Contact info admin
@app.route('/admin/contact', methods=['GET', 'POST'])
def admin_contact():
    if request.method == 'POST':
        email = request.form['email']
        phone = request.form['phone']
        address = request.form['address']
        c = db.cursor()
        try:
            c.execute("""
                UPDATE contact_info 
                SET email=%s, phone=%s, address=%s 
                WHERE id=1
            """, (email, phone, address))
            db.commit()
        finally:
            c.close()
        return redirect('/admin/contact')

    c = db.cursor(dictionary=True)
    try:
        c.execute("SELECT * FROM contact_info LIMIT 1")
        data = c.fetchone()
    finally:
        c.close()
    return render_template('admin_contact.html', contact=data)

# Note: removed duplicate '/' route (kept index above)

# ============================================
# Application Entry Point
# ============================================
if __name__ == '__main__':
    # debug mode useful during development; set to False in production
    app.run(debug=True, host='127.0.0.1', port=5000)
