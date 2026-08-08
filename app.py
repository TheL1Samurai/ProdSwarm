import os
from flask import Flask, render_template, request, redirect, url_for, jsonify
from models import db, Project, Requirement, AcceptanceTestCase, SystemArchitecture, SystemTestCase, SystemModule, CADModel, IntegrationTestCase, UnitTestCase, Simulation
from datetime import datetime
import sys
from pathlib import Path
import uuid

from agents import (
    conversational_chat,
    generate_requirement, generate_acceptance_test,
    generate_architecture, generate_system_test, 
    generate_module, generate_cad_model, 
    generate_integration_test, generate_unit_test, 
    generate_simulation
)
from langchain_core.messages import HumanMessage, AIMessage

app = Flask(__name__)

# Configure SQLite Database
basedir = os.path.abspath(os.path.dirname(__file__))
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///' + os.path.join(basedir, 'prodswarm.db')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# Add ThermalAI Engine to path
ther_path = os.path.abspath(os.path.join(basedir, '..', 'Project', 'ther'))
if ther_path not in sys.path:
    sys.path.append(ther_path)

engine_path = os.path.join(ther_path, 'engine')
if engine_path not in sys.path:
    sys.path.append(engine_path)

from geometry import GeometryEngine
from thermal_solver import ThermalSolver
from plots import PlotEngine

# Initialize DB
db.init_app(app)

@app.route('/')
def home():
    return redirect(url_for('dashboard'))

@app.route('/dashboard')
def dashboard():
    projects = Project.query.all()
    return render_template('dashboard.html', projects=projects)

@app.route('/project/new', methods=['POST'])
def new_project():
    name = request.form.get('name')
    description = request.form.get('description')
    
    project = Project(
        name=name,
        description=description,
        project_status='Draft',
        start_date=datetime.utcnow()
    )
    db.session.add(project)
    db.session.commit()
    
    return redirect(url_for('project_workspace', project_id=project.id))

@app.route('/project/<int:project_id>/workspace')
def project_workspace(project_id):
    project = Project.query.get_or_404(project_id)
    
    requirements = project.requirements
    
    acceptance_tests = []
    architectures = []
    system_tests = []
    modules = []
    cad_models = []
    integration_tests = []
    unit_tests = []
    simulations = []

    for req in requirements:
        acceptance_tests.extend(req.acceptance_tests)
        
    architectures = project.architectures
        
    for arch in architectures:
        system_tests.extend(arch.system_tests)
        modules.extend(arch.modules)
        
    for mod in modules:
        cad_models.extend(mod.cad_models)
        integration_tests.extend(mod.integration_tests)
        
    for cad in cad_models:
        unit_tests.extend(cad.unit_tests)
        simulations.extend(cad.simulations)

    context = {
        'project': project,
        'requirements': requirements,
        'acceptance_tests': acceptance_tests,
        'architectures': architectures,
        'system_tests': system_tests,
        'modules': modules,
        'cad_models': cad_models,
        'integration_tests': integration_tests,
        'unit_tests': unit_tests,
        'simulations': simulations
    }
    
    return render_template('workspace.html', **context)

LIFECYCLE_STATES = ['Draft', 'Initial Design', 'Design Iteration', 'Validation', 'Release']

@app.route('/api/project/<int:project_id>/status', methods=['POST'])
def change_status(project_id):
    project = Project.query.get_or_404(project_id)
    if request.is_json:
        data = request.json
        action = data.get('action')
        stl_file_path = data.get('stl_file_path')
    else:
        action = request.form.get('action')
        stl_file_path = request.form.get('stl_file_path')
        
    uploaded_file = request.files.get('file')
    temp_stl_path = None
    if uploaded_file and uploaded_file.filename:
        temp_stl_path = os.path.join(basedir, '..', 'temp_upload.stl')
        uploaded_file.save(temp_stl_path)
    
    current_idx = LIFECYCLE_STATES.index(project.project_status) if project.project_status in LIFECYCLE_STATES else 0
    
    if action == 'promote' and current_idx < len(LIFECYCLE_STATES) - 1:
        next_state = LIFECYCLE_STATES[current_idx + 1]
        project.project_status = next_state
        
        # --- Auto-Generation Logic ---
        if next_state == 'Initial Design':
            if not project.architectures:
                req_details_list = [f"Name: {req.name}, Desc: {req.description}, Type: {req.req_type}" for req in project.requirements]
                all_req_details = "\n".join(req_details_list)
                
                if all_req_details:
                    # 1. Generate Architecture
                    arch_data = generate_architecture(project.id, all_req_details)
                    arch = SystemArchitecture(
                        name=arch_data.name,
                        description=arch_data.description,
                        architecture_type=arch_data.architecture_type,
                        diagram_url=arch_data.diagram_url,
                        complexity_score=arch_data.complexity_score,
                        project_id=project.id,
                        lifecycle_state=next_state
                    )
                    db.session.add(arch)
                    db.session.commit() # commit to get ID
                    
                    # 2. Generate System Test
                    arch_details = f"Name: {arch.name}, Desc: {arch.description}"
                    test_data = generate_system_test(arch.id, arch_details)
                    test = SystemTestCase(
                        name=test_data.name,
                        description=test_data.description,
                        test_type=test_data.test_type,
                        steps=test_data.steps,
                        expected_results=test_data.expected_results,
                        architecture_id=arch.id,
                        lifecycle_state=next_state
                    )
                    db.session.add(test)
                    
        elif next_state == 'Design Iteration':
            for arch in project.architectures:
                if not arch.modules:
                        arch_details = f"Name: {arch.name}, Desc: {arch.description}"
                        
                        # Generate Module
                        mod_data = generate_module(arch.id, arch_details, "Core Functionality")
                        mod = SystemModule(
                            name=mod_data.name,
                            description=mod_data.description,
                            module_type=mod_data.module_type,
                            interface_specifications=mod_data.interface_specifications,
                            weight_estimate=mod_data.weight_estimate,
                            power_estimate=mod_data.power_estimate,
                            architecture_id=arch.id,
                            lifecycle_state=next_state
                        )
                        db.session.add(mod)
                        db.session.commit()
                        
                        # Generate CAD Model
                        mod_specs = f"Name: {mod.name}, Interface: {mod.interface_specifications}"
                        req_str = "\n".join([f"- {r.name}: {r.description}" for r in project.requirements])
                        cad_data = generate_cad_model(mod.id, mod_specs, req_str, arch_details)
                        cad = CADModel(
                            name=cad_data.name,
                            description=cad_data.description,
                            file_format=cad_data.file_format,
                            storage_url=cad_data.storage_url,
                            material=cad_data.material,
                            mass=cad_data.mass,
                            volume=cad_data.volume,
                            pycatia_code=cad_data.pycatia_code,
                            module_id=mod.id,
                            lifecycle_state=next_state
                        )
                        db.session.add(cad)
                        
                        # Generate Integration Test
                        it_data = generate_integration_test(mod.id, mod_specs)
                        it = IntegrationTestCase(
                            name=it_data.name,
                            description=it_data.description,
                            test_type=it_data.test_type,
                            steps=it_data.steps,
                            expected_results=it_data.expected_results,
                            acceptance_criteria=it_data.acceptance_criteria,
                            module_id=mod.id,
                            lifecycle_state=next_state
                        )
                        db.session.add(it)
                        db.session.commit()
                        
                        # Generate Unit Test for CAD
                        cad_details = f"Name: {cad.name}, Material: {cad.material}"
                        ut_data = generate_unit_test(cad.id, cad_details)
                        ut = UnitTestCase(
                            name=ut_data.name,
                            description=ut_data.description,
                            test_type=ut_data.test_type,
                            steps=ut_data.steps,
                            expected_results=ut_data.expected_results,
                            acceptance_criteria=ut_data.acceptance_criteria,
                            cad_model_id=cad.id,
                            lifecycle_state=next_state
                        )
                        db.session.add(ut)
                        
        elif next_state == 'Validation':
            for arch in project.architectures:
                for mod in arch.modules:
                    for cad in mod.cad_models:
                        if not cad.simulations:
                            cad_details = f"Name: {cad.name}, Mass: {cad.mass}"
                            sim_data = generate_simulation(cad.id, cad_details)
                            
                            # Perform Thermal Analysis on STL
                            stl_file = temp_stl_path if temp_stl_path and os.path.exists(temp_stl_path) else (cad.storage_url if cad.storage_url and os.path.exists(cad.storage_url) else os.path.join(basedir, '..', 'Material_Resilience_Subsystem.stl'))
                            results_url = sim_data.results_url
                            if os.path.exists(stl_file):
                                try:
                                    geo_engine = GeometryEngine(stl_file)
                                    geo_results = geo_engine.analyze(material="Steel")
                                    
                                    solver = ThermalSolver(mesh=geo_engine.mesh, geometry=geo_results, material="Steel")
                                    thermal_results = solver.run()
                                    
                                    import json
                                    import numpy as np
                                    
                                    plot_data = {
                                        'HeatingTime': np.array(thermal_results.get('HeatingTime', [])).tolist(),
                                        'HeatingCurve': np.array(thermal_results.get('HeatingCurve', [])).tolist(),
                                        'CoolingTime': np.array(thermal_results.get('CoolingTime', [])).tolist(),
                                        'CoolingCurve': np.array(thermal_results.get('CoolingCurve', [])).tolist()
                                    }
                                    
                                    static_sim_dir = Path(basedir) / 'static' / 'simulations'
                                    static_sim_dir.mkdir(parents=True, exist_ok=True)
                                    
                                    uid = uuid.uuid4().hex[:8]
                                    json_file = f"thermal_data_{uid}.json"
                                    
                                    with open(static_sim_dir / json_file, 'w') as f:
                                        json.dump(plot_data, f)
                                    
                                    results_url = f"/static/simulations/{json_file}"
                                except Exception as e:
                                    print(f"Error in thermal analysis: {e}")

                            sim = Simulation(
                                name=sim_data.name,
                                description=sim_data.description,
                                sim_type="Thermal Analysis (Heating/Cooling Curve)",
                                boundary_conditions=sim_data.boundary_conditions,
                                solver_settings=sim_data.solver_settings,
                                results_url=results_url,
                                cad_model_id=cad.id,
                                lifecycle_state=next_state
                            )
                            db.session.add(sim)

    elif action == 'demote' and current_idx > 0:
        current_state = project.project_status
        project.project_status = LIFECYCLE_STATES[current_idx - 1]
        
        if current_state == 'Validation':
            for arch in project.architectures:
                for mod in arch.modules:
                    for cad in mod.cad_models:
                        for sim in cad.simulations:
                            db.session.delete(sim)
        elif current_state == 'Design Iteration':
            for arch in project.architectures:
                for mod in arch.modules:
                    for cad in mod.cad_models:
                        for ut in cad.unit_tests:
                            db.session.delete(ut)
                        for sim in cad.simulations:
                            db.session.delete(sim)
                        db.session.delete(cad)
                    for it in mod.integration_tests:
                        db.session.delete(it)
                    db.session.delete(mod)
        elif current_state == 'Initial Design':
            for arch in project.architectures:
                for mod in arch.modules:
                    for cad in mod.cad_models:
                        for ut in cad.unit_tests:
                            db.session.delete(ut)
                        for sim in cad.simulations:
                            db.session.delete(sim)
                        db.session.delete(cad)
                    for it in mod.integration_tests:
                        db.session.delete(it)
                    db.session.delete(mod)
                for st in arch.system_tests:
                    db.session.delete(st)
                db.session.delete(arch)
        
    db.session.commit()
    return jsonify({"success": True, "new_status": project.project_status})

@app.route('/api/chat', methods=['POST'])
def api_chat():
    data = request.json
    history = data.get('messages', [])
    project_id = data.get('project_id')
    
    project_status = 'Draft'
    context_str = ""
    if project_id:
        project = Project.query.get(project_id)
        if project:
            project_status = project.project_status
            
            context_str = "Current Project Context:\n"
            for req in project.requirements:
                context_str += f"- Requirement: {req.name} ({req.req_type})\n"
            for arch in project.architectures:
                context_str += f"  - Architecture: {arch.name} ({arch.architecture_type})\n"
                for mod in arch.modules:
                    context_str += f"    - Module: {mod.name} ({mod.module_type})\n"
                    for cad in mod.cad_models:
                        context_str += f"      - CAD Model: {cad.name} (Format: {cad.file_format})\n"
                            
    # Convert dicts to LangChain messages
    lc_messages = []
    for msg in history:
        if msg['role'] == 'user':   
            lc_messages.append(HumanMessage(content=msg['content']))
        else:
            lc_messages.append(AIMessage(content=msg['content']))
            
    response = conversational_chat(lc_messages, project_status=project_status, context=context_str)
    return jsonify({"response": response.content})

@app.route('/api/project/<int:project_id>/formalize', methods=['POST'])
def api_formalize(project_id):
    project = Project.query.get_or_404(project_id)
    data = request.json
    text_to_formalize = data.get('text')
    try:
        if project.project_status == 'Draft':
            # 1. Generate Structured Requirements (returns list)
            req_list = generate_requirement(project_id, text_to_formalize)
            for req_data in req_list.requirements:
                new_req = Requirement(
                    project_id=project_id, name=req_data.name, description=req_data.description,
                    req_type=req_data.req_type, priority=req_data.priority, source=req_data.source,
                    rationale=req_data.rationale, verification_method=req_data.verification_method, lifecycle_state='Draft'
                )
                db.session.add(new_req)
                db.session.commit()
                
                # 2. Generate Acceptance Test Cases (returns list)
                test_details = f"Requirement: {new_req.name}\nDescription: {new_req.description}"
                test_list = generate_acceptance_test(new_req.id, test_details)
                for test_data in test_list.test_cases:
                    new_test = AcceptanceTestCase(
                        requirement_id=new_req.id, name=test_data.name, description=test_data.description,
                        test_type=test_data.test_type, steps=test_data.steps, expected_results=test_data.expected_results,
                        acceptance_criteria=test_data.acceptance_criteria, status='Draft'
                    )
                    db.session.add(new_test)
                db.session.commit()
                
        else:
            quantity = int(data.get('quantity', 1))
            for _ in range(quantity):
                if project.project_status == 'Initial Design':
                    arch_data = generate_architecture(project.id, text_to_formalize)
                    arch = SystemArchitecture(
                        name=arch_data.name, description=arch_data.description, architecture_type=arch_data.architecture_type,
                        diagram_url=arch_data.diagram_url, complexity_score=arch_data.complexity_score, project_id=project.id, lifecycle_state='Initial Design'
                    )
                    db.session.add(arch)
                    db.session.commit()
                    
                    arch_details = f"Name: {arch.name}, Desc: {arch.description}"
                    test_data = generate_system_test(arch.id, arch_details)
                    test = SystemTestCase(
                        name=test_data.name, description=test_data.description, test_type=test_data.test_type,
                        steps=test_data.steps, expected_results=test_data.expected_results, architecture_id=arch.id, lifecycle_state='Initial Design'
                    )
                    db.session.add(test)
                    db.session.commit()
                    
                elif project.project_status == 'Design Iteration':
                    if not project.architectures:
                        return jsonify({"success": False, "error": "No Architecture exists to attach Module to."})
                    arch = project.architectures[0]
                    
                    mod_data = generate_module(arch.id, text_to_formalize, "Brainstormed Module")
                    mod = SystemModule(
                        name=mod_data.name, description=mod_data.description, module_type=mod_data.module_type,
                        interface_specifications=mod_data.interface_specifications, weight_estimate=mod_data.weight_estimate,
                        power_estimate=mod_data.power_estimate, architecture_id=arch.id, lifecycle_state='Design Iteration'
                    )
                    db.session.add(mod)
                    db.session.commit()
                    
                    mod_specs = f"Name: {mod.name}, Interface: {mod.interface_specifications}"
                    cad_data = generate_cad_model(mod.id, mod_specs)
                    cad = CADModel(
                        name=cad_data.name, description=cad_data.description, file_format=cad_data.file_format,
                        storage_url=cad_data.storage_url, material=cad_data.material, mass=cad_data.mass, volume=cad_data.volume,
                        module_id=mod.id, lifecycle_state='Design Iteration'
                    )
                    db.session.add(cad)
                    db.session.commit()
                    
                elif project.project_status == 'Validation':
                    # find first cad model
                    cad_model = None
                    if project.architectures:
                        for arch in project.architectures:
                            if arch.modules:
                                for mod in arch.modules:
                                    if mod.cad_models:
                                        cad_model = mod.cad_models[0]
                                        break
                    
                    if not cad_model:
                        return jsonify({"success": False, "error": "No CAD Model exists to simulate."})
                        
                    sim_data = generate_simulation(cad_model.id, text_to_formalize)
                    
                    # Perform Thermal Analysis on STL
                    stl_file = cad_model.storage_url if cad_model.storage_url and os.path.exists(cad_model.storage_url) else os.path.join(basedir, '..', 'Material_Resilience_Subsystem.stl')
                    results_url = sim_data.results_url
                    if os.path.exists(stl_file):
                        try:
                            geo_engine = GeometryEngine(stl_file)
                            geo_results = geo_engine.analyze(material="Steel")
                            
                            solver = ThermalSolver(mesh=geo_engine.mesh, geometry=geo_results, material="Steel")
                            thermal_results = solver.run()
                            
                            plot_engine = PlotEngine(mesh=geo_engine.mesh, geometry=geo_results, thermal=thermal_results)
                            static_sim_dir = Path(basedir) / 'static' / 'simulations'
                            static_sim_dir.mkdir(parents=True, exist_ok=True)
                            plot_engine.output = static_sim_dir
                            
                            plot_engine.heating_curve()
                            
                            uid = uuid.uuid4().hex[:8]
                            heating_img = f"heating_{uid}.png"
                            
                            os.rename(static_sim_dir / "heating_curve.png", static_sim_dir / heating_img)
                            
                            results_url = f"/static/simulations/{heating_img}"
                        except Exception as e:
                            print(f"Error in thermal analysis: {e}")

                    sim = Simulation(
                        name=sim_data.name, description=sim_data.description, sim_type="Thermal Analysis (Heating/Cooling Curve)",
                        boundary_conditions=sim_data.boundary_conditions, solver_settings=sim_data.solver_settings,
                        results_url=results_url, cad_model_id=cad_model.id, lifecycle_state='Validation'
                    )
                    db.session.add(sim)
                    db.session.commit()
            
        return jsonify({"success": True})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)})

MODEL_MAP = {
    'requirement': Requirement,
    'acceptance_test': AcceptanceTestCase,
    'architecture': SystemArchitecture,
    'system_test': SystemTestCase,
    'module': SystemModule,
    'cad_model': CADModel,
    'integration_test': IntegrationTestCase,
    'unit_test': UnitTestCase,
    'simulation': Simulation
}

@app.route('/api/artifact/<string:artifact_type>/<int:artifact_id>/edit', methods=['POST'])
def edit_artifact(artifact_type, artifact_id):
    data = request.json
    model_class = MODEL_MAP.get(artifact_type)
    if not model_class:
        return jsonify({"success": False, "error": "Unknown artifact type"})
        
    obj = model_class.query.get_or_404(artifact_id)
    
    # Generic update based on provided JSON keys
    for key, value in data.items():
        if hasattr(obj, key) and key != 'id':
            setattr(obj, key, value)
            
    db.session.commit()
    return jsonify({"success": True})

from agents import fix_cad_model
@app.route('/api/cad/<int:cad_id>/fix', methods=['POST'])
def api_fix_cad(cad_id):
    data = request.json
    error_message = data.get('error_message')
    if not error_message:
        return jsonify({"success": False, "error": "Error message required."})
        
    cad = CADModel.query.get_or_404(cad_id)
    mod = SystemModule.query.get(cad.module_id)
    arch = SystemArchitecture.query.get(mod.architecture_id)
    project = Project.query.get(arch.project_id)
    
    req_str = "\n".join([f"- {r.name}: {r.description}" for r in project.requirements])
    arch_details = f"Name: {arch.name}, Desc: {arch.description}"
    mod_specs = f"Name: {mod.name}, Interface: {mod.interface_specifications}"
    
    try:
        fixed_data = fix_cad_model(mod.id, mod_specs, req_str, arch_details, cad.pycatia_code or "", error_message)
        cad.pycatia_code = fixed_data.pycatia_code
        db.session.commit()
        return jsonify({"success": True, "new_code": cad.pycatia_code})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)})

@app.route('/api/artifact/<string:artifact_type>/<int:artifact_id>/delete', methods=['POST'])
def delete_artifact(artifact_type, artifact_id):
    model_class = MODEL_MAP.get(artifact_type)
    if not model_class:
        return jsonify({"success": False, "error": "Unknown artifact type"})
        
    obj = model_class.query.get_or_404(artifact_id)
    
    # Simple cascade handling for requirement
    if artifact_type == 'requirement':
        AcceptanceTestCase.query.filter_by(requirement_id=obj.id).delete()
        
    db.session.delete(obj)
    db.session.commit()
    return jsonify({"success": True})

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True, port=5000)
