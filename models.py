from datetime import datetime
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()

class LifecycleMixin:
    """Base mixin to give all entities an ID, name, description, lifecycle, and revision."""
    id = db.Column(db.Integer, primary_key=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    lifecycle_state = db.Column(db.String(50), default='Draft')
    revision = db.Column(db.Integer, default=1)
    name = db.Column(db.String(255), nullable=False)
    description = db.Column(db.Text, nullable=True)

class TestCaseMixin:
    """Base mixin for all test cases across the V-Model."""
    test_type = db.Column(db.String(50), default='Manual') # e.g., Automated, Manual
    steps = db.Column(db.Text, nullable=True)
    expected_results = db.Column(db.Text, nullable=True)
    acceptance_criteria = db.Column(db.Text, nullable=True)
    actual_results = db.Column(db.Text, nullable=True)
    status = db.Column(db.String(50), default='Not Run') # e.g., Pass, Fail, Not Run

class Project(LifecycleMixin, db.Model):
    __tablename__ = 'projects'
    start_date = db.Column(db.DateTime, nullable=True)
    end_date = db.Column(db.DateTime, nullable=True)
    budget = db.Column(db.Float, nullable=True)
    project_status = db.Column(db.String(50), default='Draft') # Draft, Initial Design, Design Iteration, Validation, Release
    iteration_number = db.Column(db.Integer, default=0)
    
    requirements = db.relationship('Requirement', backref='project', lazy=True)
    architectures = db.relationship('SystemArchitecture', backref='project', lazy=True)

class Requirement(LifecycleMixin, db.Model):
    __tablename__ = 'requirements'
    req_type = db.Column(db.String(50), nullable=True) # e.g., Functional, Non-functional, Performance
    priority = db.Column(db.String(50), default='Medium') # High, Medium, Low
    source = db.Column(db.String(100), nullable=True) # e.g., Customer, Internal, Standard
    rationale = db.Column(db.Text, nullable=True)
    verification_method = db.Column(db.String(50), nullable=True) # e.g., Test, Demonstration, Analysis, Inspection

    project_id = db.Column(db.Integer, db.ForeignKey('projects.id'), nullable=False)
    acceptance_tests = db.relationship('AcceptanceTestCase', backref='requirement', lazy=True)

class AcceptanceTestCase(LifecycleMixin, TestCaseMixin, db.Model):
    __tablename__ = 'acceptance_test_cases'
    requirement_id = db.Column(db.Integer, db.ForeignKey('requirements.id'), nullable=False)

class SystemArchitecture(LifecycleMixin, db.Model):
    __tablename__ = 'system_architectures'
    architecture_type = db.Column(db.String(50), nullable=True) # e.g., Logical, Physical, Functional
    diagram_url = db.Column(db.String(500), nullable=True)
    complexity_score = db.Column(db.Integer, nullable=True)

    project_id = db.Column(db.Integer, db.ForeignKey('projects.id'), nullable=False)
    modules = db.relationship('SystemModule', backref='architecture', lazy=True)
    system_tests = db.relationship('SystemTestCase', backref='architecture', lazy=True)

class SystemTestCase(LifecycleMixin, TestCaseMixin, db.Model):
    __tablename__ = 'system_test_cases'
    architecture_id = db.Column(db.Integer, db.ForeignKey('system_architectures.id'), nullable=False)

class SystemModule(LifecycleMixin, db.Model):
    __tablename__ = 'system_modules'
    module_type = db.Column(db.String(50), nullable=True) # e.g., Hardware, Software, Electrical, Mechanical
    interface_specifications = db.Column(db.Text, nullable=True)
    weight_estimate = db.Column(db.Float, nullable=True)
    power_estimate = db.Column(db.Float, nullable=True)

    architecture_id = db.Column(db.Integer, db.ForeignKey('system_architectures.id'), nullable=False)
    cad_models = db.relationship('CADModel', backref='module', lazy=True)
    integration_tests = db.relationship('IntegrationTestCase', backref='module', lazy=True)

class IntegrationTestCase(LifecycleMixin, TestCaseMixin, db.Model):
    __tablename__ = 'integration_test_cases'
    module_id = db.Column(db.Integer, db.ForeignKey('system_modules.id'), nullable=False)

class CADModel(LifecycleMixin, db.Model):
    __tablename__ = 'cad_models'
    file_format = db.Column(db.String(50), nullable=True) # e.g., STEP, IGES, SLDPRT
    storage_url = db.Column(db.String(500), nullable=True)
    material = db.Column(db.String(100), nullable=True)
    mass = db.Column(db.Float, nullable=True)
    volume = db.Column(db.Float, nullable=True)
    pycatia_code = db.Column(db.Text, nullable=True)

    module_id = db.Column(db.Integer, db.ForeignKey('system_modules.id'), nullable=False)
    unit_tests = db.relationship('UnitTestCase', backref='cad_model', lazy=True)
    simulations = db.relationship('Simulation', backref='cad_model', lazy=True)

class UnitTestCase(LifecycleMixin, TestCaseMixin, db.Model):
    __tablename__ = 'unit_test_cases'
    cad_model_id = db.Column(db.Integer, db.ForeignKey('cad_models.id'), nullable=False)

class Simulation(LifecycleMixin, db.Model):
    __tablename__ = 'simulations'
    sim_type = db.Column(db.String(50), nullable=True) # e.g., FEA, CFD, Thermal, Kinematics
    boundary_conditions = db.Column(db.Text, nullable=True)
    solver_settings = db.Column(db.Text, nullable=True)
    results_url = db.Column(db.String(500), nullable=True)

    cad_model_id = db.Column(db.Integer, db.ForeignKey('cad_models.id'), nullable=False)
