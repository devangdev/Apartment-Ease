from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()

# Association table for many-to-many relationship between Users and Flats
user_flat_association = db.Table('user_flat',
    db.Column('user_id', db.Integer, db.ForeignKey('user.id')),
    db.Column('flat_id', db.Integer, db.ForeignKey('flat.id'))
)

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password = db.Column(db.String(120), nullable=False)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    role = db.Column(db.String(50), nullable=False)
    job_type = db.Column(db.String(50), nullable=True)  # For workers: plumbing, electrician, household

    # Corrected association reference here
    flats = db.relationship('Flat', secondary=user_flat_association, backref='residents')

    def __repr__(self):
        return f"<User {self.username}, Role: {self.role}>"

class Flat(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    flat_number = db.Column(db.String(10), nullable=False, unique=True)

    def __repr__(self):
        return f"<Flat {self.flat_number}>"

class ServiceRequest(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    resident_id = db.Column(db.Integer, db.ForeignKey("user.id"))
    worker_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)
    
    job_type = db.Column(db.String(50))
    issue = db.Column(db.String(255), nullable=False)
    status = db.Column(db.String(50), default="Pending")

    resident = db.relationship('User', foreign_keys=[resident_id])
    worker = db.relationship('User', foreign_keys=[worker_id])
    
    def __repr__(self):
        return f"<ServiceRequest #{self.id}, Status: {self.status}>"

