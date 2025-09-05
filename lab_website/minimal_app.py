from flask import Flask, render_template, request, redirect, url_for, flash, session, jsonify, Response, send_from_directory
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required, current_user
from flask_wtf.csrf import CSRFProtect
from flask_bcrypt import Bcrypt
from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField, SubmitField, BooleanField, SelectField, TextAreaField, EmailField
from wtforms.validators import DataRequired, Length, Email, EqualTo, ValidationError, Regexp
from datetime import datetime, timedelta
from sqlalchemy import func, or_
from werkzeug.utils import secure_filename
import os
import csv
from io import StringIO
from flask_wtf.file import FileField, FileAllowed, FileRequired
import json

# Initialize Flask app
app = Flask(__name__)

# Configuration with absolute path
basedir = os.path.abspath(os.path.dirname(__file__))
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY') or 'nomad-lab-secret-key-2025-very-secure'
app.config['SQLALCHEMY_DATABASE_URI'] = os.environ.get('DATABASE_URL') or f'sqlite:///{os.path.join(basedir, "nomad_lab.db")}'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['PERMANENT_SESSION_LIFETIME'] = timedelta(hours=2)
app.config['SESSION_COOKIE_SECURE'] = False
app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'
app.config['WTF_CSRF_ENABLED'] = True
app.config['WTF_CSRF_TIME_LIMIT'] = 3600

# Upload folder configuration for software files
UPLOAD_FOLDER = os.path.join(basedir, 'uploads')
ALLOWED_EXTENSIONS = {'txt', 'pdf', 'py', 'm', 'mat', 'zip', 'exe', 'jar', 'docx', 'xlsx'}

app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = 100 * 1024 * 1024  # 100MB max file size

# Create upload directory if it doesn't exist
if not os.path.exists(UPLOAD_FOLDER):
    os.makedirs(UPLOAD_FOLDER)

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

# ⚠️ CRITICAL: Initialize SQLAlchemy with the CORRECT pattern
db = SQLAlchemy()          # ← Create instance WITHOUT app
db.init_app(app)           # ← Then bind to app

# Initialize other extensions
login_manager = LoginManager(app)
csrf = CSRFProtect(app)
bcrypt = Bcrypt(app)

# Configure login manager
login_manager.login_view = 'login'
login_manager.login_message = 'Please log in to access this page.'
login_manager.login_message_category = 'info'

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# ===== DATABASE MODELS =====

class User(UserMixin, db.Model):
    __tablename__ = 'user'
    __table_args__ = {'extend_existing': True}
    
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False, index=True)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(128), nullable=False)
    first_name = db.Column(db.String(50), nullable=False)
    last_name = db.Column(db.String(50), nullable=False)
    
    # Role and Status Fields
    role = db.Column(db.String(20), nullable=False, default='member')
    affiliation = db.Column(db.String(200), nullable=False)
    research_interests = db.Column(db.Text)
    
    # Account Status
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    is_approved = db.Column(db.Boolean, default=False, nullable=False)
    email_verified = db.Column(db.Boolean, default=False, nullable=False)
    
    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    last_login = db.Column(db.DateTime)
    approved_at = db.Column(db.DateTime)
    approved_by = db.Column(db.Integer, db.ForeignKey('user.id'))
    
    # Security Fields
    failed_login_attempts = db.Column(db.Integer, default=0)
    locked_until = db.Column(db.DateTime)

    def set_password(self, password):
        """Hash and set password"""
        self.password_hash = bcrypt.generate_password_hash(password).decode('utf-8')

    def check_password(self, password):
        """Check if provided password matches hash"""
        return bcrypt.check_password_hash(self.password_hash, password)
    
    def get_full_name(self):
        """Return full name"""
        return f"{self.first_name} {self.last_name}"
    
    def is_admin(self):
        """Check if user is admin"""
        return self.role == 'admin'
    
    def is_member(self):
        """Check if user is lab member"""
        return self.role in ['admin', 'member']
    
    def can_access_lab_resources(self):
        """Check if user can access lab resources"""
        return self.is_active and self.is_approved and self.role in ['admin', 'member']
    
    def get_status_badge(self):
        """Get status badge for display"""
        if not self.is_active:
            return {'class': 'danger', 'text': 'Inactive'}
        elif not self.is_approved:
            return {'class': 'warning', 'text': 'Pending Approval'}
        else:
            return {'class': 'success', 'text': 'Active'}
    
    def get_role_badge(self):
        """Get role badge for display"""
        role_colors = {
            'admin': 'primary',
            'member': 'success', 
            'collaborator': 'info'
        }
        return {'class': role_colors.get(self.role, 'secondary'), 'text': self.role.title()}
    
    def __repr__(self):
        return f'<User {self.username}>'

class ActivityLog(db.Model):
    __tablename__ = 'activity_log'
    __table_args__ = {'extend_existing': True}
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    action = db.Column(db.String(100), nullable=False)
    details = db.Column(db.Text)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)
    ip_address = db.Column(db.String(45))
    
    user = db.relationship('User', backref=db.backref('activities', lazy=True))

class CollaborationRequest(db.Model):
    __tablename__ = 'collaboration_request'
    __table_args__ = {'extend_existing': True}
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), nullable=False)
    institution = db.Column(db.String(200), nullable=False)
    project_title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=False)
    status = db.Column(db.String(20), default='pending')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class News(db.Model):
    __tablename__ = 'news'
    __table_args__ = {'extend_existing': True}
    
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=False)
    category = db.Column(db.String(50), nullable=False)
    date = db.Column(db.DateTime, default=datetime.utcnow)
    image_url = db.Column(db.String(200))
    link = db.Column(db.String(200))
    is_featured = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

# ===== INVENTORY MODELS =====

class Chemical(db.Model):
    __tablename__ = 'chemical'
    __table_args__ = {'extend_existing': True}
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    formula = db.Column(db.String(50), nullable=False)
    cas_number = db.Column(db.String(20))
    purity = db.Column(db.String(20), nullable=False)
    quantity = db.Column(db.Float, nullable=False)
    unit = db.Column(db.String(10), nullable=False)
    location = db.Column(db.String(100), nullable=False)
    supplier = db.Column(db.String(100))
    cost_per_unit = db.Column(db.Float)
    safety_notes = db.Column(db.Text)
    expiry_date = db.Column(db.Date)
    minimum_stock_level = db.Column(db.Float, default=0)
    is_hazardous = db.Column(db.Boolean, default=False)
    qr_code_data = db.Column(db.String(200))
    added_by = db.Column(db.Integer, db.ForeignKey('user.id'))
    added_at = db.Column(db.DateTime, default=datetime.utcnow)
    last_updated = db.Column(db.DateTime, default=datetime.utcnow)
    
    def __repr__(self):
        return f'<Chemical {self.name}>'

class PLDTarget(db.Model):
    __tablename__ = 'pld_target'
    __table_args__ = {'extend_existing': True}
    
    id = db.Column(db.Integer, primary_key=True)
    material = db.Column(db.String(100), nullable=False)
    composition = db.Column(db.String(100), nullable=False)
    diameter = db.Column(db.String(20), nullable=False)
    thickness = db.Column(db.String(20), nullable=False)
    condition = db.Column(db.String(50), nullable=False)
    location = db.Column(db.String(100), nullable=False)
    supplier = db.Column(db.String(100))
    cost = db.Column(db.Float)
    usage_count = db.Column(db.Integer, default=0)
    max_usage_cycles = db.Column(db.Integer, default=100)
    notes = db.Column(db.Text)
    qr_code_data = db.Column(db.String(200))
    added_by = db.Column(db.Integer, db.ForeignKey('user.id'))
    added_at = db.Column(db.DateTime, default=datetime.utcnow)
    last_used = db.Column(db.DateTime)
    
    def __repr__(self):
        return f'<PLDTarget {self.material}>'

class SputteringTarget(db.Model):
    __tablename__ = 'sputtering_target'
    __table_args__ = {'extend_existing': True}
    
    id = db.Column(db.Integer, primary_key=True)
    material = db.Column(db.String(100), nullable=False)
    composition = db.Column(db.String(100), nullable=False)
    diameter = db.Column(db.String(20), nullable=False)
    power_rating = db.Column(db.String(20), nullable=False)
    condition = db.Column(db.String(50), nullable=False)
    location = db.Column(db.String(100), nullable=False)
    supplier = db.Column(db.String(100))
    cost = db.Column(db.Float)
    usage_hours = db.Column(db.Float, default=0.0)
    max_usage_hours = db.Column(db.Float, default=1000.0)
    notes = db.Column(db.Text)
    qr_code_data = db.Column(db.String(200))
    added_by = db.Column(db.Integer, db.ForeignKey('user.id'))
    added_at = db.Column(db.DateTime, default=datetime.utcnow)
    last_used = db.Column(db.DateTime)
    
    def __repr__(self):
        return f'<SputteringTarget {self.material}>'

class SoftwareCode(db.Model):
    __tablename__ = 'software_code'
    __table_args__ = {'extend_existing': True}
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text, nullable=False)
    category = db.Column(db.String(50))
    version = db.Column(db.String(20), nullable=False)
    file_path = db.Column(db.String(500), nullable=False)
    file_name = db.Column(db.String(200), nullable=False)
    file_size = db.Column(db.BigInteger)
    programming_language = db.Column(db.String(50))
    requirements = db.Column(db.Text)
    author = db.Column(db.String(100))
    license_type = db.Column(db.String(50))
    download_count = db.Column(db.Integer, default=0)
    is_active = db.Column(db.Boolean, default=True)
    added_by = db.Column(db.Integer, db.ForeignKey('user.id'))
    added_at = db.Column(db.DateTime, default=datetime.utcnow)
    last_updated = db.Column(db.DateTime, default=datetime.utcnow)
    
    def __repr__(self):
        return f'<SoftwareCode {self.name}>'
    
# ===== FACILITIES MANAGEMENT MODEL =====

class Facility(db.Model):
    __tablename__ = 'facilities'
    __table_args__ = {'extend_existing': True}
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    model = db.Column(db.String(100))
    manufacturer = db.Column(db.String(100))
    category = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text)
    specifications = db.Column(db.Text)
    location = db.Column(db.String(100))
    status = db.Column(db.String(50), default='Operational')
    contact_person = db.Column(db.String(100))
    contact_email = db.Column(db.String(120))
    booking_required = db.Column(db.Boolean, default=False)
    main_image = db.Column(db.String(200))  # filename in static/images/facilities/
    gallery_images = db.Column(db.Text)  # JSON array of image filenames
    installation_date = db.Column(db.Date)
    is_operational = db.Column(db.Boolean, default=True)
    added_by = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def __repr__(self):
        return f'<Facility {self.name}>'
    
    def get_status_badge(self):
        """Return Bootstrap badge class for status"""
        status_colors = {
            'Operational': 'success',
            'Maintenance': 'warning',
            'Under Repair': 'danger',
            'Decommissioned': 'secondary'
        }
        return status_colors.get(self.status, 'secondary')
    
    def get_gallery_images_list(self):
        """Return list of gallery image filenames"""
        if self.gallery_images:
            import json
            try:
                return json.loads(self.gallery_images)
            except:
                return []
        return []


# ===== FORMS =====

class LoginForm(FlaskForm):
    username = StringField('Username or Email', 
                          validators=[DataRequired(), Length(min=3, max=80)],
                          render_kw={"placeholder": "Enter your username or email", "class": "form-control"})
    
    password = PasswordField('Password', 
                           validators=[DataRequired()],
                           render_kw={"placeholder": "Enter your password", "class": "form-control"})
    
    remember_me = BooleanField('Remember Me', 
                              render_kw={"class": "form-check-input"})
    
    submit = SubmitField('Sign In', 
                        render_kw={"class": "btn btn-primary btn-lg w-100"})

class RegistrationForm(FlaskForm):
    username = StringField('Username', 
                          validators=[
                              DataRequired(), 
                              Length(min=3, max=20),
                              Regexp(r'^[A-Za-z0-9_]+$', message='Username must contain only letters, numbers, and underscores')
                          ],
                          render_kw={"placeholder": "Choose a unique username", "class": "form-control"})
    
    email = EmailField('Email Address', 
                      validators=[DataRequired(), Email()],
                      render_kw={"placeholder": "your.email@iisc.ac.in", "class": "form-control"})
    
    first_name = StringField('First Name', 
                            validators=[DataRequired(), Length(min=2, max=50)],
                            render_kw={"placeholder": "Your first name", "class": "form-control"})
    
    last_name = StringField('Last Name', 
                           validators=[DataRequired(), Length(min=2, max=50)],
                           render_kw={"placeholder": "Your last name", "class": "form-control"})
    
    password = PasswordField('Password', 
                           validators=[
                               DataRequired(), 
                               Length(min=8, max=128),
                               Regexp(r'^(?=.*[a-z])(?=.*[A-Z])(?=.*\d)', 
                                     message='Password must contain at least one lowercase letter, one uppercase letter, and one number')
                           ],
                           render_kw={"placeholder": "Create a strong password", "class": "form-control"})
    
    confirm_password = PasswordField('Confirm Password', 
                                   validators=[
                                       DataRequired(), 
                                       EqualTo('password', message='Passwords must match')
                                   ],
                                   render_kw={"placeholder": "Confirm your password", "class": "form-control"})
    
    role = SelectField('Role', 
                      choices=[('member', 'Lab Member'), ('collaborator', 'External Collaborator')],
                      validators=[DataRequired()],
                      render_kw={"class": "form-select"})
    
    affiliation = StringField('Institution/Affiliation', 
                            validators=[DataRequired(), Length(min=2, max=200)],
                            render_kw={"placeholder": "Your institution or company", "class": "form-control"})
    
    research_interests = TextAreaField('Research Interests',
                                     validators=[Length(max=500)],
                                     render_kw={"placeholder": "Brief description of your research interests (optional)", 
                                               "class": "form-control", "rows": 3})
    
    terms_accepted = BooleanField('I agree to the lab policies and terms of use', 
                                validators=[DataRequired(message='You must accept the terms to register')],
                                render_kw={"class": "form-check-input"})
    
    submit = SubmitField('Register Account', 
                        render_kw={"class": "btn btn-success btn-lg w-100"})
    
    def validate_username(self, username):
        user = User.query.filter_by(username=username.data).first()
        if user:
            raise ValidationError('Username already taken. Please choose a different one.')
    
    def validate_email(self, email):
        user = User.query.filter_by(email=email.data).first()
        if user:
            raise ValidationError('Email address already registered. Please use a different email.')

class ProfileForm(FlaskForm):
    first_name = StringField('First Name', 
                            validators=[DataRequired(), Length(min=2, max=50)],
                            render_kw={"class": "form-control"})
    
    last_name = StringField('Last Name', 
                           validators=[DataRequired(), Length(min=2, max=50)],
                           render_kw={"class": "form-control"})
    
    email = EmailField('Email Address', 
                      validators=[DataRequired(), Email()],
                      render_kw={"class": "form-control"})
    
    affiliation = StringField('Institution/Affiliation', 
                            validators=[DataRequired(), Length(min=2, max=200)],
                            render_kw={"class": "form-control"})
    
    research_interests = TextAreaField('Research Interests',
                                     validators=[Length(max=500)],
                                     render_kw={"class": "form-control", "rows": 3})
    
    submit = SubmitField('Update Profile', 
                        render_kw={"class": "btn btn-primary"})

class ChangePasswordForm(FlaskForm):
    current_password = PasswordField('Current Password', 
                                   validators=[DataRequired()],
                                   render_kw={"class": "form-control"})
    
    new_password = PasswordField('New Password', 
                               validators=[
                                   DataRequired(), 
                                   Length(min=8, max=128),
                                   Regexp(r'^(?=.*[a-z])(?=.*[A-Z])(?=.*\d)', 
                                         message='Password must contain at least one lowercase letter, one uppercase letter, and one number')
                               ],
                               render_kw={"class": "form-control"})
    
    confirm_password = PasswordField('Confirm New Password', 
                                   validators=[
                                       DataRequired(), 
                                       EqualTo('new_password', message='Passwords must match')
                                   ],
                                   render_kw={"class": "form-control"})
    
    submit = SubmitField('Change Password', 
                        render_kw={"class": "btn btn-warning"})
    


# ===== HELPER FUNCTIONS =====

def log_activity(user_id, action, details=None):
    """Log user activity for audit trail"""
    try:
        ip_address = request.remote_addr
    except RuntimeError:
        ip_address = "127.0.0.1"
    
    activity = ActivityLog(
        user_id=user_id,
        action=action,
        details=details,
        ip_address=ip_address
    )
    db.session.add(activity)
    db.session.commit()

# ===== ROUTES - BASIC PAGES =====

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/research')
def research():
    return render_template('research.html')

@app.route('/team')
def team():
    return render_template('team.html')

@app.route('/publications')
def publications():
    return render_template('publications.html')

@app.route('/facilities')
def facilities():
    # Simple route - no complex logic
    facilities_list = []
    
    # If you have facility data, use it
    if 'Facility' in globals():
        facilities_list = Facility.query.filter_by(is_operational=True).all()
    else:
        # Temporary dummy data for testing
        class DummyFacility:
            def __init__(self, name, category, description):
                self.name = name
                self.category = category
                self.description = description
                self.main_image = None
                self.location = "Lab Building"
                self.status = "Operational"
        
        facilities_list = [
            DummyFacility("PLD System", "Growth", "Pulsed laser deposition for thin film growth"),
            DummyFacility("XRD", "Characterization", "X-ray diffraction for structural analysis"),
            DummyFacility("AFM", "Characterization", "Atomic force microscopy for surface analysis")
        ]
    
    return render_template('facilities.html', facilities=facilities_list)

@app.route('/contact')
def contact():
    """Display contact page"""
    return render_template('contact.html')

@app.route('/contact/submit', methods=['POST'])
def submit_contact():
    """Handle contact form submission"""
    if request.method == 'POST':
        # Get form data
        first_name = request.form.get('first_name')
        last_name = request.form.get('last_name')
        email = request.form.get('email')
        phone = request.form.get('phone', '')
        inquiry_type = request.form.get('inquiry_type')
        subject = request.form.get('subject')
        message = request.form.get('message')
        
        # Here you would typically:
        # 1. Save to database
        # 2. Send email notification
        # 3. Log the inquiry
        
        # For now, just flash a success message
        flash('Thank you for your message! We\'ll get back to you within 24 hours.', 'success')
        return redirect(url_for('contact'))
    
    return redirect(url_for('contact'))


@app.route('/opportunities')
def opportunities():
    return render_template('opportunities.html')

@app.route('/instruments')
def instruments():
    """Display laboratory instruments"""
    
    # Simple instrument class
    class Instrument:
        def __init__(self, id, name, category, description, status):
            self.id = id
            self.name = name
            self.category = category
            self.description = description
            self.status = status

    # Sample data - this will always work
    instruments_data = [
        Instrument(1, "PLD System", "Growth", "Pulsed laser deposition system for thin films.", "Operational"),
        Instrument(2, "XRD", "Characterization", "X-ray diffraction for structural analysis.", "Operational"),
        Instrument(3, "SEM", "Characterization", "Scanning electron microscope.", "Maintenance"),
        Instrument(4, "AFM", "Characterization", "Atomic force microscope.", "Operational"),
        Instrument(5, "Sputtering System", "Growth", "RF/DC sputtering for thin films.", "Operational"),
    ]
    
    return render_template('instruments.html', instruments=instruments_data)

# ===== AUTHENTICATION ROUTES =====

@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('index'))
    
    form = LoginForm()
    
    if form.validate_on_submit():
        user = User.query.filter(
            (User.username == form.username.data) | 
            (User.email == form.username.data)
        ).first()
        
        if user and user.check_password(form.password.data):
            if not user.is_active:
                flash('Your account has been deactivated. Please contact the administrator.', 'danger')
                return redirect(url_for('login'))
            
            user.failed_login_attempts = 0
            user.last_login = datetime.utcnow()
            db.session.commit()
            
            login_user(user, remember=form.remember_me.data)
            log_activity(user.id, 'Login', f'User logged in from {request.remote_addr}')
            flash(f'Welcome back, {user.get_full_name()}!', 'success')
            
            next_page = request.args.get('next')
            if not next_page or not next_page.startswith('/'):
                if user.is_admin():
                    next_page = url_for('admin_dashboard')
                elif user.can_access_lab_resources():
                    next_page = url_for('member_dashboard')
                else:
                    next_page = url_for('index')
            
            return redirect(next_page)
        else:
            if user:
                user.failed_login_attempts += 1
                db.session.commit()
            flash('Invalid username/email or password.', 'danger')
    
    return render_template('login.html', form=form)

@app.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('index'))
    
    form = RegistrationForm()
    
    if form.validate_on_submit():
        try:
            print(f"🚀 Creating user: {form.username.data}")
            
            user = User(
                username=form.username.data,
                email=form.email.data.lower(),
                first_name=form.first_name.data,
                last_name=form.last_name.data,
                role=form.role.data,
                affiliation=form.affiliation.data,
                research_interests=form.research_interests.data,
                is_active=True,
                is_approved=False,
                email_verified=False
            )
            user.set_password(form.password.data)
            
            db.session.add(user)
            db.session.commit()
            
            log_activity(user.id, 'Registration', f'New user registered: {user.username}')
            
            print(f"✅ User created successfully: {user.username}")
            flash('Registration successful! Your account is pending admin approval. You will be notified once approved.', 'success')
            flash('Please check your email for verification instructions.', 'info')
            
            return redirect(url_for('login'))
        
        except Exception as e:
            db.session.rollback()
            print(f"❌ Registration error: {e}")
            flash(f'Registration failed: {str(e)}', 'danger')
    
    # Show validation errors
    if form.errors:
        for field, errors in form.errors.items():
            for error in errors:
                flash(f'{field}: {error}', 'danger')
                print(f"Form validation error - {field}: {error}")
    
    return render_template('register.html', form=form)

@app.route('/logout')
@login_required
def logout():
    user_name = current_user.get_full_name()
    log_activity(current_user.id, 'Logout', f'User logged out from {request.remote_addr}')
    logout_user()
    flash(f'You have been logged out successfully, {user_name}!', 'info')
    return redirect(url_for('index'))

# ===== DASHBOARD ROUTES =====

@app.route('/member-dashboard')
@login_required
def member_dashboard():
    if not current_user.can_access_lab_resources():
        flash('Your account is pending approval. Please contact the administrator.', 'warning')
        return redirect(url_for('index'))
    
    # Get recent activity
    recent_activities = ActivityLog.query.filter_by(user_id=current_user.id)\
                                        .order_by(ActivityLog.timestamp.desc())\
                                        .limit(10).all()
    
    # Get basic lab statistics for members
    lab_stats = {
        'total_chemicals': Chemical.query.count(),
        'total_pld_targets': PLDTarget.query.count(),
        'total_sputtering_targets': SputteringTarget.query.count(),
        'recent_news': News.query.order_by(News.created_at.desc()).limit(3).all()
    }
    
    return render_template('member_dashboard.html', 
                         recent_activities=recent_activities,
                         lab_stats=lab_stats)

@app.route('/admin-dashboard')
@login_required
def admin_dashboard():
    if not current_user.is_admin():
        flash('Admin access required!', 'error')
        return redirect(url_for('index'))
    
    # Get comprehensive system statistics
    stats = {
        'total_users': User.query.count(),
        'pending_approvals': User.query.filter_by(is_approved=False, is_active=True).count(),
        'active_users': User.query.filter_by(is_active=True, is_approved=True).count(),
        'inactive_users': User.query.filter_by(is_active=False).count(),
        'recent_registrations': User.query.filter(User.created_at >= datetime.utcnow() - timedelta(days=7)).count(),
        'admin_count': User.query.filter_by(role='admin').count(),
        'member_count': User.query.filter_by(role='member').count(),
        'collaborator_count': User.query.filter_by(role='collaborator').count()
    }
    
    # Recent activities
    recent_activities = ActivityLog.query.order_by(ActivityLog.timestamp.desc())\
                                        .limit(15).all()
    
    # Users needing approval
    pending_users = User.query.filter_by(is_approved=False, is_active=True)\
                              .order_by(User.created_at.desc()).all()
    
    return render_template('admin_dashboard.html', 
                         stats=stats,
                         recent_activities=recent_activities,
                         pending_users=pending_users)

# ===== USER MANAGEMENT ROUTES =====

@app.route('/admin/users')
@login_required
def admin_users():
    if not current_user.is_admin():
        flash('Admin access required!', 'error')
        return redirect(url_for('index'))
    
    # Get filter parameters
    status_filter = request.args.get('status', 'all')
    role_filter = request.args.get('role', 'all')
    search_query = request.args.get('search', '')
    
    # Base query
    query = User.query
    
    # Apply filters
    if status_filter == 'active':
        query = query.filter_by(is_active=True, is_approved=True)
    elif status_filter == 'pending':
        query = query.filter_by(is_approved=False, is_active=True)
    elif status_filter == 'inactive':
        query = query.filter_by(is_active=False)
    
    if role_filter != 'all':
        query = query.filter_by(role=role_filter)
    
    if search_query:
        search_pattern = f'%{search_query}%'
        query = query.filter(
            or_(
                User.username.ilike(search_pattern),
                User.email.ilike(search_pattern),
                User.first_name.ilike(search_pattern),
                User.last_name.ilike(search_pattern)
            )
        )
    
    # Get results
    users = query.order_by(User.created_at.desc()).all()
    
    return render_template('admin_users.html', 
                         users=users,
                         status_filter=status_filter,
                         role_filter=role_filter,
                         search_query=search_query)

@app.route('/admin/approve-user/<int:user_id>', methods=['POST'])
@login_required
def approve_user(user_id):
    if not current_user.is_admin():
        flash('Admin access required!', 'error')
        return redirect(url_for('index'))
    
    user = User.query.get_or_404(user_id)
    user.is_approved = True
    user.approved_at = datetime.utcnow()
    user.approved_by = current_user.id
    db.session.commit()
    
    log_activity(current_user.id, 'User Approval', f'Approved user: {user.username}')
    flash(f'User {user.get_full_name()} has been approved successfully!', 'success')
    
    return redirect(request.referrer or url_for('admin_dashboard'))

@app.route('/admin/reject-user/<int:user_id>', methods=['POST'])
@login_required
def reject_user(user_id):
    if not current_user.is_admin():
        flash('Admin access required!', 'error')
        return redirect(url_for('index'))
    
    user = User.query.get_or_404(user_id)
    user.is_active = False
    db.session.commit()
    
    log_activity(current_user.id, 'User Rejection', f'Rejected user: {user.username}')
    flash(f'User {user.get_full_name()} has been rejected.', 'warning')
    
    return redirect(request.referrer or url_for('admin_dashboard'))

@app.route('/admin/toggle-user-status/<int:user_id>', methods=['POST'])
@login_required  
def toggle_user_status(user_id):
    if not current_user.is_admin():
        flash('Admin access required!', 'error')
        return redirect(url_for('index'))
    
    user = User.query.get_or_404(user_id)
    if user.id == current_user.id:
        flash('You cannot deactivate your own account!', 'error')
        return redirect(request.referrer or url_for('admin_users'))
    
    user.is_active = not user.is_active
    db.session.commit()
    
    status = 'activated' if user.is_active else 'deactivated'
    log_activity(current_user.id, 'User Status Change', f'{status.title()} user: {user.username}')
    flash(f'User {user.get_full_name()} has been {status}.', 'success')
    
    return redirect(request.referrer or url_for('admin_users'))

@app.route('/admin/change-user-role/<int:user_id>', methods=['POST'])
@login_required
def change_user_role(user_id):
    if not current_user.is_admin():
        flash('Admin access required!', 'error')
        return redirect(url_for('index'))
    
    user = User.query.get_or_404(user_id)
    new_role = request.form.get('role')
    
    if new_role not in ['admin', 'member', 'collaborator']:
        flash('Invalid role specified!', 'error')
        return redirect(request.referrer or url_for('admin_users'))
    
    if user.id == current_user.id and new_role != 'admin':
        flash('You cannot change your own admin role!', 'error')
        return redirect(request.referrer or url_for('admin_users'))
    
    old_role = user.role
    user.role = new_role
    db.session.commit()
    
    log_activity(current_user.id, 'Role Change', f'Changed {user.username} role from {old_role} to {new_role}')
    flash(f'Changed {user.get_full_name()}\'s role to {new_role}!', 'success')
    
    return redirect(request.referrer or url_for('admin_users'))

# ===== PROFILE MANAGEMENT ROUTES =====

@app.route('/profile', methods=['GET', 'POST'])
@login_required
def profile():
    form = ProfileForm()
    
    if form.validate_on_submit():
        current_user.first_name = form.first_name.data
        current_user.last_name = form.last_name.data
        current_user.email = form.email.data
        current_user.affiliation = form.affiliation.data
        current_user.research_interests = form.research_interests.data
        db.session.commit()
        
        log_activity(current_user.id, 'Profile Update', 'User updated profile information')
        flash('Your profile has been updated successfully!', 'success')
        return redirect(url_for('profile'))
    
    # Pre-populate form with current data
    if request.method == 'GET':
        form.first_name.data = current_user.first_name
        form.last_name.data = current_user.last_name
        form.email.data = current_user.email
        form.affiliation.data = current_user.affiliation
        form.research_interests.data = current_user.research_interests
    
    return render_template('profile.html', form=form)

@app.route('/change-password', methods=['GET', 'POST'])
@login_required
def change_password():
    form = ChangePasswordForm()
    
    if form.validate_on_submit():
        if not current_user.check_password(form.current_password.data):
            flash('Current password is incorrect.', 'error')
            return redirect(url_for('change_password'))
        
        current_user.set_password(form.new_password.data)
        db.session.commit()
        
        log_activity(current_user.id, 'Password Change', 'User changed password')
        flash('Your password has been changed successfully!', 'success')
        return redirect(url_for('profile'))
    
    return render_template('change_password.html', form=form)

# ===== INVENTORY ROUTES =====

@app.route('/inventory')
@login_required
def inventory_dashboard():
    """Main inventory dashboard with all categories"""
    if not current_user.can_access_lab_resources():
        flash('Your account is pending approval. Please contact administrator.', 'warning')
        return redirect(url_for('index'))
    
    # Get counts for dashboard
    chemical_count = Chemical.query.count()
    pld_count = PLDTarget.query.count()
    sputtering_count = SputteringTarget.query.count()
    software_count = SoftwareCode.query.filter_by(is_active=True).count()
    
    # Get recent items for quick view
    recent_chemicals = Chemical.query.order_by(Chemical.added_at.desc()).limit(5).all()
    recent_pld = PLDTarget.query.order_by(PLDTarget.added_at.desc()).limit(5).all()
    recent_sputtering = SputteringTarget.query.order_by(SputteringTarget.added_at.desc()).limit(5).all()
    recent_software = SoftwareCode.query.filter_by(is_active=True).order_by(SoftwareCode.added_at.desc()).limit(5).all()
    
    return render_template('inventory_dashboard.html',
                         chemical_count=chemical_count,
                         pld_count=pld_count,
                         sputtering_count=sputtering_count,
                         software_count=software_count,
                         recent_chemicals=recent_chemicals,
                         recent_pld=recent_pld,
                         recent_sputtering=recent_sputtering,
                         recent_software=recent_software)

# ===== CHEMICAL ROUTES =====

@app.route('/inventory/chemicals')
@login_required
def list_chemicals():
    """List all chemicals"""
    if not current_user.can_access_lab_resources():
        flash('Access denied.', 'error')
        return redirect(url_for('index'))
    
    search = request.args.get('search', '')
    page = request.args.get('page', 1, type=int)
    
    query = Chemical.query
    if search:
        query = query.filter(Chemical.name.contains(search) | 
                           Chemical.formula.contains(search))
    
    chemicals = query.order_by(Chemical.name).paginate(
        page=page, per_page=20, error_out=False)
    
    return render_template('chemicals_list.html', chemicals=chemicals, search=search)

@app.route('/inventory/add-chemical', methods=['GET', 'POST'])
@login_required
def add_chemical():
    """Add new chemical (Admin only)"""
    if not current_user.is_admin():
        flash('Admin access required!', 'error')
        return redirect(url_for('list_chemicals'))
    
    if request.method == 'POST':
        try:
            chemical = Chemical(
                name=request.form['name'],
                formula=request.form['formula'],
                cas_number=request.form.get('cas_number'),
                purity=request.form['purity'],
                quantity=float(request.form['quantity']),
                unit=request.form['unit'],
                location=request.form['location'],
                supplier=request.form.get('supplier'),
                cost_per_unit=float(request.form['cost_per_unit']) if request.form.get('cost_per_unit') else None,
                safety_notes=request.form.get('safety_notes'),
                minimum_stock_level=float(request.form.get('minimum_stock_level', 0)),
                is_hazardous=bool(request.form.get('is_hazardous')),
                added_by=current_user.id
            )
            
            db.session.add(chemical)
            db.session.commit()
            
            log_activity(current_user.id, 'Chemical Added', f'Added chemical: {chemical.name}')
            flash(f'Chemical "{chemical.name}" added successfully!', 'success')
            return redirect(url_for('list_chemicals'))
            
        except Exception as e:
            db.session.rollback()
            flash(f'Error adding chemical: {str(e)}', 'error')
    
    return render_template('add_chemical.html')

# ===== PLD TARGET ROUTES =====

@app.route('/inventory/pld-targets')
@login_required
def list_pld_targets():
    """List all PLD targets"""
    if not current_user.can_access_lab_resources():
        flash('Access denied.', 'error')
        return redirect(url_for('index'))
    
    search = request.args.get('search', '')
    page = request.args.get('page', 1, type=int)
    
    query = PLDTarget.query
    if search:
        query = query.filter(PLDTarget.material.contains(search) | 
                           PLDTarget.composition.contains(search))
    
    pld_targets = query.order_by(PLDTarget.material).paginate(
        page=page, per_page=20, error_out=False)
    
    return render_template('pld_targets_list.html', pld_targets=pld_targets, search=search)

@app.route('/inventory/add-pld-target', methods=['GET', 'POST'])
@login_required
def add_pld_target():
    """Add new PLD target (Admin only)"""
    if not current_user.is_admin():
        flash('Admin access required!', 'error')
        return redirect(url_for('list_pld_targets'))
    
    if request.method == 'POST':
        try:
            pld_target = PLDTarget(
                material=request.form['material'],
                composition=request.form['composition'],
                diameter=request.form['diameter'],
                thickness=request.form['thickness'],
                condition=request.form['condition'],
                location=request.form['location'],
                supplier=request.form.get('supplier'),
                cost=float(request.form['cost']) if request.form.get('cost') else None,
                max_usage_cycles=int(request.form.get('max_usage_cycles', 100)),
                notes=request.form.get('notes'),
                added_by=current_user.id
            )
            
            db.session.add(pld_target)
            db.session.commit()
            
            log_activity(current_user.id, 'PLD Target Added', f'Added PLD target: {pld_target.material}')
            flash(f'PLD Target "{pld_target.material}" added successfully!', 'success')
            return redirect(url_for('list_pld_targets'))
            
        except Exception as e:
            db.session.rollback()
            flash(f'Error adding PLD target: {str(e)}', 'error')
    
    return render_template('add_pld_target.html')

# ===== SPUTTERING TARGET ROUTES =====

@app.route('/inventory/sputtering-targets')
@login_required
def list_sputtering_targets():
    """List all sputtering targets"""
    if not current_user.can_access_lab_resources():
        flash('Access denied.', 'error')
        return redirect(url_for('index'))
    
    search = request.args.get('search', '')
    page = request.args.get('page', 1, type=int)
    
    query = SputteringTarget.query
    if search:
        query = query.filter(SputteringTarget.material.contains(search) | 
                           SputteringTarget.composition.contains(search))
    
    sputtering_targets = query.order_by(SputteringTarget.material).paginate(
        page=page, per_page=20, error_out=False)
    
    return render_template('sputtering_targets_list.html', sputtering_targets=sputtering_targets, search=search)

@app.route('/inventory/add-sputtering-target', methods=['GET', 'POST'])
@login_required
def add_sputtering_target():
    """Add new sputtering target (Admin only)"""
    if not current_user.is_admin():
        flash('Admin access required!', 'error')
        return redirect(url_for('list_sputtering_targets'))
    
    if request.method == 'POST':
        try:
            sputtering_target = SputteringTarget(
                material=request.form['material'],
                composition=request.form['composition'],
                diameter=request.form['diameter'],
                power_rating=request.form['power_rating'],
                condition=request.form['condition'],
                location=request.form['location'],
                supplier=request.form.get('supplier'),
                cost=float(request.form['cost']) if request.form.get('cost') else None,
                max_usage_hours=float(request.form.get('max_usage_hours', 1000.0)),
                notes=request.form.get('notes'),
                added_by=current_user.id
            )
            
            db.session.add(sputtering_target)
            db.session.commit()
            
            log_activity(current_user.id, 'Sputtering Target Added', f'Added sputtering target: {sputtering_target.material}')
            flash(f'Sputtering Target "{sputtering_target.material}" added successfully!', 'success')
            return redirect(url_for('list_sputtering_targets'))
            
        except Exception as e:
            db.session.rollback()
            flash(f'Error adding sputtering target: {str(e)}', 'error')
    
    return render_template('add_sputtering_target.html')

# ===== SOFTWARE & CODE ROUTES =====

@app.route('/inventory/software')
@login_required
def list_software():
    """List all software and code"""
    if not current_user.can_access_lab_resources():
        flash('Access denied.', 'error')
        return redirect(url_for('index'))
    
    search = request.args.get('search', '')
    category = request.args.get('category', '')
    page = request.args.get('page', 1, type=int)
    
    query = SoftwareCode.query.filter_by(is_active=True)
    
    if search:
        query = query.filter(SoftwareCode.name.contains(search) | 
                           SoftwareCode.description.contains(search))
    
    if category:
        query = query.filter_by(category=category)
    
    software_list = query.order_by(SoftwareCode.name).paginate(
        page=page, per_page=20, error_out=False)
    
    # Get categories for filter
    categories = db.session.query(SoftwareCode.category).filter(
        SoftwareCode.category.isnot(None),
        SoftwareCode.is_active == True
    ).distinct().all()
    categories = [cat[0] for cat in categories if cat[0]]
    
    return render_template('software_list.html', 
                         software_list=software_list, 
                         search=search, 
                         category=category,
                         categories=categories)

@app.route('/inventory/add-software', methods=['GET', 'POST'])
@login_required
def add_software():
    """Add new software (Admin only)"""
    if not current_user.is_admin():
        flash('Admin access required!', 'error')
        return redirect(url_for('list_software'))
    
    if request.method == 'POST':
        try:
            # Handle file upload
            if 'file' not in request.files:
                flash('No file selected!', 'error')
                return redirect(request.url)
            
            file = request.files['file']
            if file.filename == '':
                flash('No file selected!', 'error')
                return redirect(request.url)
            
            if file and allowed_file(file.filename):
                filename = secure_filename(file.filename)
                # Create unique filename to avoid conflicts
                timestamp = datetime.utcnow().strftime('%Y%m%d_%H%M%S_')
                unique_filename = timestamp + filename
                file_path = os.path.join(app.config['UPLOAD_FOLDER'], unique_filename)
                file.save(file_path)
                
                # Get file size
                file_size = os.path.getsize(file_path)
                
                software = SoftwareCode(
                    name=request.form['name'],
                    description=request.form['description'],
                    category=request.form.get('category'),
                    version=request.form['version'],
                    file_path=unique_filename,  # Store relative path
                    file_name=filename,  # Original filename
                    file_size=file_size,
                    programming_language=request.form.get('programming_language'),
                    requirements=request.form.get('requirements'),
                    author=request.form.get('author', current_user.get_full_name()),
                    license_type=request.form.get('license_type'),
                    added_by=current_user.id
                )
                
                db.session.add(software)
                db.session.commit()
                
                log_activity(current_user.id, 'Software Added', f'Added software: {software.name} v{software.version}')
                flash(f'Software "{software.name}" uploaded successfully!', 'success')
                return redirect(url_for('list_software'))
            else:
                flash('Invalid file type! Allowed types: txt, pdf, py, m, mat, zip, exe, jar, docx, xlsx', 'error')
                
        except Exception as e:
            db.session.rollback()
            flash(f'Error uploading software: {str(e)}', 'error')
    
    return render_template('add_software.html')

@app.route('/inventory/download-software/<int:software_id>')
@login_required
def download_software(software_id):
    """Download software file"""
    if not current_user.can_access_lab_resources():
        flash('Access denied.', 'error')
        return redirect(url_for('list_software'))
    
    software = SoftwareCode.query.get_or_404(software_id)
    
    if not software.is_active:
        flash('Software is no longer available.', 'error')
        return redirect(url_for('list_software'))
    
    file_path = os.path.join(app.config['UPLOAD_FOLDER'], software.file_path)
    
    if not os.path.exists(file_path):
        flash('File not found on server.', 'error')
        return redirect(url_for('list_software'))
    
    # Update download count
    software.download_count += 1
    db.session.commit()
    
    # Log download activity
    log_activity(current_user.id, 'Software Download', f'Downloaded {software.name} v{software.version}')
    
    return send_from_directory(app.config['UPLOAD_FOLDER'], 
                             software.file_path,
                             as_attachment=True,
                             download_name=software.file_name)

# ===== UTILITY ROUTES =====

@app.route('/inventory/delete/<item_type>/<int:item_id>', methods=['POST'])
@login_required
def delete_inventory_item(item_type, item_id):
    """Delete inventory item (Admin only)"""
    if not current_user.is_admin():
        flash('Admin access required!', 'error')
        return redirect(url_for('inventory_dashboard'))
    
    try:
        if item_type == 'chemical':
            item = Chemical.query.get_or_404(item_id)
            item_name = item.name
            redirect_url = 'list_chemicals'
        elif item_type == 'pld_target':
            item = PLDTarget.query.get_or_404(item_id)
            item_name = item.material
            redirect_url = 'list_pld_targets'
        elif item_type == 'sputtering_target':
            item = SputteringTarget.query.get_or_404(item_id)
            item_name = item.material
            redirect_url = 'list_sputtering_targets'
        elif item_type == 'software':
            item = SoftwareCode.query.get_or_404(item_id)
            item_name = item.name
            # Delete file from server
            file_path = os.path.join(app.config['UPLOAD_FOLDER'], item.file_path)
            if os.path.exists(file_path):
                os.remove(file_path)
            redirect_url = 'list_software'
        else:
            flash('Invalid item type!', 'error')
            return redirect(url_for('inventory_dashboard'))
        
        db.session.delete(item)
        db.session.commit()
        
        log_activity(current_user.id, f'{item_type.title()} Deleted', f'Deleted {item_type}: {item_name}')
        flash(f'{item_type.replace("_", " ").title()} "{item_name}" deleted successfully!', 'success')
        
    except Exception as e:
        db.session.rollback()
        flash(f'Error deleting item: {str(e)}', 'error')
    
    return redirect(url_for(redirect_url))

# ===== DATA EXPORT ROUTES =====

@app.route('/admin/export-users')
@login_required
def export_users():
    if not current_user.is_admin():
        flash('Admin access required!', 'error')
        return redirect(url_for('index'))
    
    users = User.query.all()
    
    # Create CSV content
    output = StringIO()
    writer = csv.writer(output)
    
    # Write header
    writer.writerow([
        'ID', 'Username', 'Email', 'First Name', 'Last Name', 
        'Role', 'Affiliation', 'Active', 'Approved', 
        'Created At', 'Last Login'
    ])
    
    # Write user data
    for user in users:
        writer.writerow([
            user.id,
            user.username,
            user.email,
            user.first_name,
            user.last_name,
            user.role,
            user.affiliation,
            'Yes' if user.is_active else 'No',
            'Yes' if user.is_approved else 'No',
            user.created_at.strftime('%Y-%m-%d %H:%M:%S'),
            user.last_login.strftime('%Y-%m-%d %H:%M:%S') if user.last_login else 'Never'
        ])
    
    output.seek(0)
    
    # Create response
    return Response(
        output.getvalue(),
        mimetype='text/csv',
        headers={'Content-Disposition': 'attachment; filename=nomad_lab_users.csv'}
    )

# ===== DATABASE INITIALIZATION =====

def init_db():
    """Initialize database and create default admin user"""
    with app.app_context():
        db.create_all()
        
        admin = User.query.filter_by(username='admin').first()
        if not admin:
            admin = User(
                username='admin',
                email='admin@nomadlab.iisc.ac.in',
                first_name='NOMAD',
                last_name='Administrator',
                role='admin',
                affiliation='IISc - Materials Research Centre',
                research_interests='Lab Administration and Management',
                is_active=True,
                is_approved=True,
                email_verified=True
            )
            admin.set_password('admin123')
            db.session.add(admin)
            db.session.commit()
            
            log_activity(admin.id, 'Account Creation', 'Default admin account created')
            
            print("✅ Default admin user created:")
            print("   Username: admin")
            print("   Password: admin123")
            print("   ⚠️  IMPORTANT: Change the admin password after first login!")

if __name__ == '__main__':
    init_db()
    print("🚀 NOMAD Lab Website - Complete Management System")
    print(f"🗂️  Database: {os.path.join(basedir, 'nomad_lab.db')}")
    print("🎉 All features included:")
    print("   - User Authentication & Authorization")
    print("   - Admin Dashboard with User Management") 
    print("   - Member Dashboard")
    print("   - Profile Management System")
    print("   - Complete Inventory Management:")
    print("     * Chemical Inventory")
    print("     * PLD Target Management")
    print("     * Sputtering Target Management") 
    print("     * Software & Code Repository")
    print("   - Activity Logging & Audit Trail")
    print("   - CSV Export Functionality")
    print("   - Role-based Access Control")
    print("   - CSRF Protection & Security")
    app.run(debug=True)
