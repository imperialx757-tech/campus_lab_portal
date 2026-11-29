import base64
import csv
import io
import os
from datetime import datetime, date as date_cls
from flask import Flask, render_template, redirect, url_for, request, flash, Response
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from models import db, User, Resource, Booking

app = Flask(__name__)
# Set SECRET_KEY in your environment for real use; the fallback is for local development only.
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'cse-mini-project-secret-key')
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///campus.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['UPLOAD_FOLDER'] = os.path.join(app.root_path, 'static', 'uploads')
app.config['MAX_CONTENT_LENGTH'] = 4 * 1024 * 1024  # 4 MB upload limit

ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'webp'}
MIN_PASSWORD_LENGTH = 6
DEFAULT_CATEGORY = 'Lab Peripherals'

# Small grey placeholder image, written to static/uploads/default.png if it is missing.
DEFAULT_IMAGE_B64 = (
    "iVBORw0KGgoAAAANSUhEUgAAAEAAAABACAIAAAAlC+aJAAAAT0lEQVR42u3PQQkAAAgEsOufUwRbGMG3MFiBpadei4CAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgIDAZQFgTTKGVmljvwAAAABJRU5ErkJggg=="
)

os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
_default_path = os.path.join(app.config['UPLOAD_FOLDER'], 'default.png')
if not os.path.exists(_default_path):
    with open(_default_path, 'wb') as _f:
        _f.write(base64.b64decode(DEFAULT_IMAGE_B64))

db.init_app(app)
login_manager = LoginManager()
login_manager.login_view = 'login'
login_manager.init_app(app)
    # --- Seed Practical CSE Lab Systems & Peripherals ---
def seed_database():
    if not User.query.filter_by(email='admin@college.edu').first():
        admin = User(
            name='Lab In-Charge',
            email='admin@college.edu',
            password_hash=generate_password_hash('admin123'),
            role='admin'
        )
        db.session.add(admin)

    if Resource.query.count() == 0:
        items = [
            Resource(name='CSE Lab-1 PC #01 (Ubuntu + Python)', category='Lab Workstations', total_qty=1, available_qty=1),
            Resource(name='CSE Lab-1 PC #02 (Windows + VS Code)', category='Lab Workstations', total_qty=1, available_qty=1),
            Resource(name='AI/ML GPU Workstation #01 (RTX)', category='Lab Workstations', total_qty=1, available_qty=1),
            Resource(name='USB Optical Mouse', category='Lab Peripherals', total_qty=25, available_qty=25),
            Resource(name='Wired Mechanical Keyboard', category='Lab Peripherals', total_qty=20, available_qty=20),
            Resource(name='HDMI to VGA Adapter', category='Cables & Adapters', total_qty=15, available_qty=15),
        ]
        db.session.bulk_save_objects(items)

    db.session.commit()


# Runs both locally and when imported by PythonAnywhere WSGI
with app.app_context():
    db.create_all()
    seed_database()


if __name__ == '__main__':
    app.run(debug=True)

    db.create_all()
    seed_database()

@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))


# --- Helpers ---
def admin_required():
    """Return a redirect if the current user is not an admin, otherwise None."""
    if current_user.role != 'admin':
        return redirect(url_for('student_dash'))
    return None


def parse_int(value, default=None):
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def allowed_image(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


@app.errorhandler(413)
def file_too_large(_error):
    flash('That file is too large. Please upload an image under 4 MB.', 'danger')
    return redirect(request.referrer or url_for('index'))


# --- Auth Routes ---
@app.route('/')
def index():
    if current_user.is_authenticated:
        return redirect(url_for('admin_dash' if current_user.role == 'admin' else 'student_dash'))
    return redirect(url_for('login'))


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        action = request.form.get('action')
        email = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')

        if action == 'register':
            name = request.form.get('name', '').strip()

            if not name or not email or not password:
                flash('Name, email and password are required.', 'danger')
                return redirect(url_for('login'))
            if '@' not in email:
                flash('Please enter a valid email address.', 'danger')
                return redirect(url_for('login'))
            if len(password) < MIN_PASSWORD_LENGTH:
                flash(f'Password must be at least {MIN_PASSWORD_LENGTH} characters.', 'danger')
                return redirect(url_for('login'))
            if User.query.filter_by(email=email).first():
                flash('Email already registered!', 'danger')
                return redirect(url_for('login'))

            new_user = User(
                name=name,
                email=email,
                password_hash=generate_password_hash(password),
                role='student'
            )
            db.session.add(new_user)
            db.session.commit()
            flash('Registration successful! Please log in.', 'success')
            return redirect(url_for('login'))

        user = User.query.filter_by(email=email).first()
        if user and check_password_hash(user.password_hash, password):
            login_user(user)
            return redirect(url_for('admin_dash' if user.role == 'admin' else 'student_dash'))
        flash('Invalid email or password.', 'danger')

    return render_template('login.html')


@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('login'))


# --- Student Routes ---
@app.route('/student')
@login_required
def student_dash():
    if current_user.role != 'student':
        return redirect(url_for('admin_dash'))

    search_query = request.args.get('q', '').strip()
    category_filter = request.args.get('category', 'All')

    all_resources = Resource.query.all()

    query = Resource.query
    if search_query:
        query = query.filter(Resource.name.ilike(f'%{search_query}%'))
    if category_filter and category_filter != 'All':
        query = query.filter(Resource.category == category_filter)
    filtered_resources = query.all()

    categories = sorted({r.category for r in all_resources if r.category})
    my_bookings = (
        Booking.query.filter_by(user_id=current_user.id)
        .order_by(Booking.created_at.desc())
        .all()
    )

    return render_template(
        'student_dash.html',
        resources=filtered_resources,
        all_resources=all_resources,
        categories=categories,
        selected_category=category_filter,
        search_query=search_query,
        bookings=my_bookings
    )


@app.route('/book', methods=['POST'])
@login_required
def book_resource():
    if current_user.role != 'student':
        return redirect(url_for('admin_dash'))

    resource_id = parse_int(request.form.get('resource_id'))
    date = request.form.get('date', '').strip()
    time_slot = request.form.get('time_slot', '').strip()
    purpose = request.form.get('purpose', '').strip()

    if resource_id is None:
        flash('Invalid item selected.', 'danger')
        return redirect(url_for('student_dash'))

    if not date or not time_slot:
        flash('Please choose a date and a time slot.', 'danger')
        return redirect(url_for('student_dash'))

    try:
        booking_date = datetime.strptime(date, '%Y-%m-%d').date()
    except ValueError:
        flash('Invalid date format.', 'danger')
        return redirect(url_for('student_dash'))

    if booking_date < date_cls.today():
        flash('You cannot book a date in the past.', 'danger')
        return redirect(url_for('student_dash'))

    resource = db.get_or_404(Resource, resource_id)

    if resource.available_qty <= 0:
        flash('Selected system or item is currently unavailable.', 'danger')
        return redirect(url_for('student_dash'))

    duplicate = Booking.query.filter(
        Booking.user_id == current_user.id,
        Booking.resource_id == resource.id,
        Booking.date == date,
        Booking.time_slot == time_slot,
        Booking.status.in_(['Pending', 'Approved'])
    ).first()

    if duplicate:
        flash('You already have an active booking for this system/item in that time slot.', 'warning')
        return redirect(url_for('student_dash'))

    slot_booked_count = Booking.query.filter(
        Booking.resource_id == resource.id,
        Booking.date == date,
        Booking.time_slot == time_slot,
        Booking.status.in_(['Pending', 'Approved'])
    ).count()

    if slot_booked_count >= resource.total_qty:
        flash(f'All units of {resource.name} are already booked for {date} ({time_slot}). Pick another slot!', 'danger')
        return redirect(url_for('student_dash'))

    booking = Booking(
        user_id=current_user.id,
        resource_id=resource.id,
        date=date,
        time_slot=time_slot,
        purpose=purpose
    )
    db.session.add(booking)
    db.session.commit()
    flash(f'Time slot ({time_slot}) reserved for {resource.name}! Awaiting Lab Admin approval.', 'success')
    return redirect(url_for('student_dash'))


# --- Admin Routes ---
@app.route('/admin')
@login_required
def admin_dash():
    denied = admin_required()
    if denied:
        return denied

    resources = Resource.query.all()
    all_bookings = Booking.query.order_by(Booking.created_at.desc()).all()

    stats = {
        'total_items': sum(r.total_qty for r in resources),
        'available_items': sum(r.available_qty for r in resources),
        'pending_requests': Booking.query.filter_by(status='Pending').count(),
        'active_loans': Booking.query.filter_by(status='Approved').count()
    }
    return render_template('admin_dash.html', resources=resources, bookings=all_bookings, stats=stats)


@app.route('/admin/add_resource', methods=['POST'])
@login_required
def add_resource():
    denied = admin_required()
    if denied:
        return denied

    name = request.form.get('name', '').strip()
    category = request.form.get('category', DEFAULT_CATEGORY).strip() or DEFAULT_CATEGORY
    qty = parse_int(request.form.get('total_qty', 1))

    if not name:
        flash('Item name is required.', 'danger')
        return redirect(url_for('admin_dash'))
    if qty is None or qty < 1:
        flash('Quantity must be a whole number of at least 1.', 'danger')
        return redirect(url_for('admin_dash'))

    image_filename = 'default.png'
    uploaded_file = request.files.get('image')
    if uploaded_file and uploaded_file.filename:
        safe_name = secure_filename(uploaded_file.filename)
        if not safe_name or not allowed_image(safe_name):
            flash('Image must be a PNG, JPG, GIF or WEBP file.', 'danger')
            return redirect(url_for('admin_dash'))
        timestamp = datetime.now().strftime('%Y%m%d%H%M%S_')
        image_filename = timestamp + safe_name
        uploaded_file.save(os.path.join(app.config['UPLOAD_FOLDER'], image_filename))

    item = Resource(
        name=name,
        category=category,
        total_qty=qty,
        available_qty=qty,
        image_file=image_filename
    )
    db.session.add(item)
    db.session.commit()
    flash('New lab item added!', 'success')
    return redirect(url_for('admin_dash'))


@app.route('/admin/restock/<int:resource_id>', methods=['POST'])
@login_required
def restock_resource(resource_id):
    denied = admin_required()
    if denied:
        return denied

    resource = db.get_or_404(Resource, resource_id)
    add_qty = parse_int(request.form.get('add_qty', 0), default=0)

    if add_qty > 0:
        resource.total_qty += add_qty
        resource.available_qty += add_qty
        db.session.commit()
        flash(f'Added {add_qty} units to {resource.name}.', 'success')
    else:
        flash('Please enter a quantity greater than zero.', 'warning')
    return redirect(url_for('admin_dash'))
@app.route('/admin/edit_resource/<int:resource_id>', methods=['POST'])
@login_required
def edit_resource(resource_id):
    if current_user.role != 'admin':
        return redirect(url_for('student_dash'))

    resource = db.get_or_404(Resource, resource_id)
    resource.name = request.form.get('name', resource.name).strip()
    resource.category = request.form.get('category', resource.category).strip()
    
    new_total = int(request.form.get('total_qty', resource.total_qty))
    new_avail = int(request.form.get('available_qty', resource.available_qty))

    # Keep available stock logically valid (between 0 and total_qty)
    resource.total_qty = max(0, new_total)
    resource.available_qty = max(0, min(new_avail, resource.total_qty))

    db.session.commit()
    flash(f'Updated {resource.name} successfully.', 'success')
    return redirect(url_for('admin_dash'))


@app.route('/admin/delete_resource/<int:resource_id>', methods=['POST'])
@login_required
def delete_resource(resource_id):
    if current_user.role != 'admin':
        return redirect(url_for('student_dash'))

    resource = db.get_or_404(Resource, resource_id)
    # Remove linked bookings first to avoid foreign key errors
    Booking.query.filter_by(resource_id=resource.id).delete()
    db.session.delete(resource)
    db.session.commit()
    flash(f'Removed {resource.name} from inventory.', 'warning')
    return redirect(url_for('admin_dash'))



# POST only: a plain link must never change booking state.
@app.route('/admin/booking/<int:booking_id>/<string:decision>', methods=['GET', 'POST'])
@login_required
def update_booking(booking_id, decision):

    denied = admin_required()
    if denied:
        return denied

    booking = db.get_or_404(Booking, booking_id)
    resource = booking.resource

    if decision == 'Approved' and booking.status == 'Pending':
        if (resource.available_qty or 0) > 0:
            booking.status = 'Approved'
            resource.available_qty -= 1
            flash('Booking approved and inventory updated.', 'success')
        else:
            flash('Cannot approve: No stock left!', 'danger')
    elif decision == 'Rejected' and booking.status == 'Pending':
        booking.status = 'Rejected'
        flash('Booking rejected.', 'warning')
    elif decision == 'Returned' and booking.status == 'Approved':
        booking.status = 'Returned'
        resource.available_qty = min((resource.available_qty or 0) + 1, resource.total_qty)
        flash('Item marked as returned and stock restored.', 'info')
    else:
        flash('That action is not valid for this booking.', 'warning')

    db.session.commit()
    return redirect(url_for('admin_dash'))


@app.route('/admin/export_csv')
@login_required
def export_csv():
    denied = admin_required()
    if denied:
        return denied

    status_filter = request.args.get('status', 'All')
    query = Booking.query.order_by(Booking.created_at.desc())
    if status_filter != 'All':
        query = query.filter_by(status=status_filter)

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        'Booking ID', 'Student Name', 'Student Email',
        'Resource Name', 'Category', 'Date', 'Time Slot',
        'Purpose', 'Status', 'Requested At'
    ])

    for b in query.all():
        writer.writerow([
            b.id, b.student.name, b.student.email,
            b.resource.name, getattr(b.resource, 'category', DEFAULT_CATEGORY),
            b.date, b.time_slot, b.purpose, b.status,
            b.created_at.strftime('%Y-%m-%d %H:%M')
        ])

    today = datetime.now().strftime('%Y-%m-%d')
    safe_status = ''.join(ch for ch in status_filter if ch.isalnum())
    filename = f'lab_bookings_{safe_status}_{today}.csv'

    return Response(
        output.getvalue(),
        mimetype='text/csv',
        headers={'Content-Disposition': f'attachment; filename={filename}'}
    )


@app.route('/admin/export_inventory_csv')
@login_required
def export_inventory_csv():
    denied = admin_required()
    if denied:
        return denied

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(['Resource ID', 'Item Name', 'Category', 'Total Quantity', 'Available Quantity', 'Currently Issued'])

    for r in Resource.query.all():
        writer.writerow([
            r.id,
            r.name,
            getattr(r, 'category', DEFAULT_CATEGORY),
            r.total_qty,
            r.available_qty,
            r.total_qty - r.available_qty
        ])

    today = datetime.now().strftime('%Y-%m-%d')
    filename = f'lab_inventory_audit_{today}.csv'

    return Response(
        output.getvalue(),
        mimetype='text/csv',
        headers={'Content-Disposition': f'attachment; filename={filename}'}
    )

with app.app_context():
    db.create_all()
    seed_database()
if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True)
