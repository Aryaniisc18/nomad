import os
from datetime import timedelta

class Config:
    # Security Configuration
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'nomad-lab-secret-key-2025-very-secure'
    
    # Database Configuration
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL') or 'sqlite:///nomad_lab.db'
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    
    # Session Configuration
    PERMANENT_SESSION_LIFETIME = timedelta(hours=2)
    SESSION_COOKIE_SECURE = False  # Set to True in production with HTTPS
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = 'Lax'
    
    # WTF Forms Configuration
    WTF_CSRF_ENABLED = True
    WTF_CSRF_TIME_LIMIT = 3600  # 1 hour
    
    # User Registration Settings
    USER_REQUIRE_EMAIL_VERIFICATION = False  # Set to True for email verification
    USER_AUTO_APPROVE = False  # Set to True to auto-approve new users
    
    # Security Settings
    BCRYPT_LOG_ROUNDS = 12  # Password hashing strength
    MAX_LOGIN_ATTEMPTS = 5
    LOGIN_ATTEMPT_TIMEOUT = 300  # 5 minutes
    
    # Mail Configuration (for future email features)
    MAIL_SERVER = os.environ.get('MAIL_SERVER')
    MAIL_PORT = int(os.environ.get('MAIL_PORT') or 587)
    MAIL_USE_TLS = os.environ.get('MAIL_USE_TLS', 'true').lower() in ['true', 'on', '1']
    MAIL_USERNAME = os.environ.get('MAIL_USERNAME')
    MAIL_PASSWORD = os.environ.get('MAIL_PASSWORD')
    
    # Lab-specific Settings
    LAB_NAME = "NOMAD Lab"
    LAB_FULL_NAME = "Nitride, Oxide, Multiferroic, Advance Device"
    LAB_EMAIL = "nomad@iisc.ac.in"
    LAB_PHONE = "+91 (80) 2293-XXXX"
