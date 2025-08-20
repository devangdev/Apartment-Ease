from flask import Flask, flash, render_template, request, redirect, url_for, session
from flask_sqlalchemy import SQLAlchemy
from models import Flat, db, User, ServiceRequest
import os

app = Flask(__name__)
app.secret_key = 'your_secret_key'

# Setup DB
basedir = os.path.abspath(os.path.dirname(__file__))
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///' + os.path.join(basedir, 'instance', 'database.db')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# Initialize DB with app
db.init_app(app)

# Routes
@app.route('/')
def home():
    return render_template('login.html')

@app.route('/signup', methods=['GET', 'POST'])
def signup():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        name = request.form['name']
        email = request.form['email']
        role = request.form['role']

        existing_user = User.query.filter_by(email=email).first()
        if existing_user:
            return "Email already registered. Please log in or use a different email."

        if role == 'admin':
            admin_secret = request.form.get('admin_secret')
            if admin_secret != 'admin123':
                return "Invalid admin secret code. Access denied."
            new_user = User(username=username, password=password, name=name, email=email, role=role)

        elif role == 'staff':
            job_type = request.form.get('job_type')
            new_user = User(username=username, password=password, name=name, email=email, role=role, job_type=job_type)

        elif role == 'resident':

            flat_number = request.form.get('flat_number', '').strip()

            if not flat_number:
                return "Flat number is required for residents."

            # Check if flat exists and already has a user
            flat = Flat.query.filter_by(flat_number=flat_number).first()
            if flat and flat.residents:
                return f"Flat {flat_number} already has a registered resident."

            # Create user and associate flat
            new_user = User(username=username, password=password, name=name, email=email, role=role)

            if not flat:
                flat = Flat(flat_number=flat_number)
                db.session.add(flat)

            new_user.flats.append(flat)


        db.session.add(new_user)
        db.session.commit()
        return redirect(url_for('login'))

    return render_template('signup.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']
        role = request.form['role']

        user = User.query.filter_by(email=email, password=password, role=role).first()
        if user:
            session['user_id'] = user.id
            session['role'] = user.role
            if role == 'resident':
                return redirect('/resident_dashboard')
            elif role == 'admin':
                return redirect('/admin_dashboard')
            elif role == 'staff':
                return redirect('/worker_dashboard')
        return "Invalid credentials or user not found"

    return render_template('login.html')

@app.route('/resident_dashboard')
def resident_dashboard():
    return render_template('resident_dashboard.html')

@app.route("/admin_dashboard")

def admin_dashboard():
    if 'user_id' not in session or session.get('role') != 'admin':
        return redirect('/login')
    # Get all pending service requests
    pending_requests = ServiceRequest.query.filter_by(status="Pending").all()

    # Create a dictionary of workers by job type
    workers = {
        "plumbing": User.query.filter_by(role='staff', job_type='plumbing').all(),
        "electrician": User.query.filter_by(role='staff', job_type='electrician').all(),
        "household": User.query.filter_by(role='staff', job_type='household').all(),
    }

    admin = User.query.get(session['user_id'])
    return render_template("admin_dashboard.html", pending_requests=pending_requests, workers=workers, admin=admin)



@app.route('/worker_dashboard', methods=["GET", "POST"])
def worker_dashboard():
    if "user_id" not in session or session.get("role") != "staff":
        return redirect("/login")

    worker_id = session["user_id"]

    if request.method == "POST":
        action = request.form.get("action")
        request_id = int(request.form.get("request_id"))
        service_request = ServiceRequest.query.get(request_id)

        if not service_request or service_request.worker_id != worker_id:
            return "Unauthorized", 403
        
        if action == "accept":
            # Check if this worker already has a task in progress
            in_progress = ServiceRequest.query.filter_by(worker_id=worker_id, status="In Progress").first()
            if in_progress:
                return "You already have a task in progress.", 400  # Better UI alert can be done here
            if service_request.status.lower() == "assigned":
                service_request.status = "In Progress"
                db.session.commit()


        elif action == "complete" and service_request.worker_id == worker_id:
            if service_request.status == "In Progress":
                service_request.status = "Completed"
                db.session.commit()

        elif action == "report":
            issue_text = request.form.get("issue_description")
            service_request.issue_description = issue_text
            db.session.commit()

        return redirect("/worker_dashboard")
    
    # Fetch only requests assigned to this worker, along with resident info
    assigned_requests = (
        db.session.query(ServiceRequest, User)
        .join(User, ServiceRequest.resident_id == User.id)
        .filter(ServiceRequest.worker_id == worker_id)
        .all()
    )

    return render_template("worker_dashboard.html", requests=assigned_requests)



@app.route("/helpdesk", methods=["GET", "POST"])
def helpdesk():
    if "user_id" not in session or session.get("role") != "resident":
        return redirect("/login")

    user_id = session["user_id"]

    if request.method == "POST":
        job_type = request.form.get("job_type")
        issue = request.form.get("issue")
        if job_type and issue:
            new_request = ServiceRequest(
                resident_id=user_id,
                job_type=job_type,
                issue=issue,
                status="Pending"
            )
            db.session.add(new_request)
            db.session.commit()
            return redirect("/helpdesk")

    # Updated query to include worker info
    requests = (
        db.session.query(ServiceRequest, User)
        .outerjoin(User, ServiceRequest.worker_id == User.id)
        .filter(ServiceRequest.resident_id == user_id)
        .all()
    )

    return render_template("helpdesk.html", requests=requests)


@app.route('/assign_worker/<int:req_id>', methods=['POST'])
def assign_worker(req_id):
    worker_id = request.form.get('worker_id')
    request_to_update = ServiceRequest.query.get(req_id)

    if not request_to_update:
        flash('Request not found.', 'danger')
        return redirect(url_for('admin_dashboard'))

    if not worker_id:
        flash('No worker selected.', 'warning')
        return redirect(url_for('admin_dashboard'))

    request_to_update.worker_id = worker_id
    request_to_update.status = 'assigned'
    db.session.commit()

    flash('Worker assigned successfully!', 'success')
    return redirect(url_for('admin_dashboard'))

@app.route("/request_history")
def request_history():
    if 'user_id' not in session or session.get('role') != 'admin':
        return redirect('/login')
    
    # Only show requests that have been assigned
    requests = ServiceRequest.query.filter(ServiceRequest.worker_id.isnot(None)).all()

    return render_template("request_history.html", requests=requests)


@app.route("/workers")
def worker_info():
    job_filter = request.args.get("job_type")

    if job_filter and job_filter.lower() != "all":
        workers = User.query.filter_by(role="staff", job_type=job_filter.lower()).all()
    else:
        workers = User.query.filter_by(role="staff").all()

    return render_template("worker_info.html", workers=workers)

@app.route('/mark_urgent', methods=["POST"])
def mark_urgent():
    if "user_id" not in session or session.get("role") != "resident":
        return redirect("/login")
    
    request_id = request.form.get("request_id")
    service_request = ServiceRequest.query.get(request_id)
    
    if service_request and service_request.resident_id == session["user_id"]:
        service_request.is_urgent = True
        db.session.commit()

    return redirect("/helpdesk")

@app.route('/logout')
def logout():
    session.clear()
    return redirect('/login')

@app.before_first_request
def create_tables():
    db.create_all()

if __name__ == '__main__':
    app.run(debug=True)
