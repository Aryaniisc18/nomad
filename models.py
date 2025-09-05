from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from datetime import datetime

# Create single db instance
db = SQLAlchemy()

class User(UserMixin, db.Model):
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
        from flask_bcrypt import Bcrypt
        from flask import current_app
        bcrypt = Bcrypt(current_app)
        self.password_hash = bcrypt.generate_password_hash(password).decode('utf-8')

    def check_password(self, password):
        """Check if provided password matches hash"""
        from flask_bcrypt import Bcrypt
        from flask import current_app
        bcrypt = Bcrypt(current_app)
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
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    action = db.Column(db.String(100), nullable=False)
    details = db.Column(db.Text)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)
    ip_address = db.Column(db.String(45))
    
    user = db.relationship('User', backref=db.backref('activities', lazy=True))

class CollaborationRequest(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), nullable=False)
    institution = db.Column(db.String(200), nullable=False)
    project_title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=False)
    status = db.Column(db.String(20), default='pending')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class Chemical(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    formula = db.Column(db.String(50), nullable=False)
    purity = db.Column(db.String(20), nullable=False)
    quantity = db.Column(db.String(50), nullable=False)
    location = db.Column(db.String(100), nullable=False)
    safety_notes = db.Column(db.Text)
    added_at = db.Column(db.DateTime, default=datetime.utcnow)

class PLDTarget(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    material = db.Column(db.String(100), nullable=False)
    composition = db.Column(db.String(100), nullable=False)
    diameter = db.Column(db.String(20), nullable=False)
    thickness = db.Column(db.String(20), nullable=False)
    condition = db.Column(db.String(50), nullable=False)
    location = db.Column(db.String(100), nullable=False)
    added_at = db.Column(db.DateTime, default=datetime.utcnow)

class SputteringTarget(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    material = db.Column(db.String(100), nullable=False)
    composition = db.Column(db.String(100), nullable=False)
    diameter = db.Column(db.String(20), nullable=False)
    power_rating = db.Column(db.String(20), nullable=False)
    condition = db.Column(db.String(50), nullable=False)
    location = db.Column(db.String(100), nullable=False)
    added_at = db.Column(db.DateTime, default=datetime.utcnow)

class News(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=False)
    category = db.Column(db.String(50), nullable=False)
    date = db.Column(db.DateTime, default=datetime.utcnow)
    image_url = db.Column(db.String(200))
    link = db.Column(db.String(200))
    is_featured = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
