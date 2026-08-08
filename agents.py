import os
import requests
import uuid
from openai import OpenAI
from dotenv import load_dotenv
from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.messages import HumanMessage, AIMessage
from schemas import (
    RequirementSchema,
    RequirementListSchema,
    SystemArchitectureSchema,
    SystemModuleSchema,
    CADModelSchema,
    AcceptanceTestCaseSchema,
    AcceptanceTestCaseListSchema,
    SystemTestCaseSchema,
    IntegrationTestCaseSchema,
    UnitTestCaseSchema,
    SimulationSchema
)

# Load environment variables
load_dotenv()

# Initialize the LLM (Standard OpenAI)
llm = ChatOpenAI(
    api_key=os.environ.get("OPENAI_API_KEY"),
    model=os.environ.get("OPENAI_MODEL_NAME", "gpt-4o"),
    temperature=0.2
)

# Initialize standard OpenAI client for images
openai_client = OpenAI(api_key=os.environ.get("OPENAI_API_KEY"))

# ==========================================
# 1. Requirements Agent
# ==========================================
requirements_prompt = ChatPromptTemplate.from_messages([
    ("system", "You are an expert Systems Requirements Engineer. Given a stakeholder request or brainstormed text, extract and generate ALL distinct, formal, structured system requirements following MBSE standards. Return them as a list. Do not limit to one unless there is only one."),
    ("user", "Project ID: {project_id}\nRequest: {user_input}")
])

requirements_agent = requirements_prompt | llm.with_structured_output(RequirementListSchema)

# ==========================================
# 2. System Architecture Agent
# ==========================================
architecture_prompt = ChatPromptTemplate.from_messages([
    ("system", "You are an expert System Architect. Given a list of system requirements for a project, design a consolidated high-level system architecture that fulfills all of them. CRITICAL: The `description` field MUST be extremely detailed. Include a comprehensive breakdown of the major subsystems, hardware/software allocations, logical/physical data flows, interfaces, and how the architecture satisfies the key requirements. Write at least 3-4 paragraphs of rich technical detail."),
    ("user", "Project ID: {project_id}\nAll Requirements Details: {all_requirements_details}")
])

architecture_agent = architecture_prompt | llm.with_structured_output(SystemArchitectureSchema)

module_prompt = ChatPromptTemplate.from_messages([
    ("system", "You are an expert Systems Engineer. Break down a system architecture into a specific functional or physical module."),
    ("user", "Architecture ID: {architecture_id}\nArchitecture Details: {architecture_details}\nModule Focus: {module_focus}")
])

module_agent = module_prompt | llm.with_structured_output(SystemModuleSchema)

# ==========================================
# 3. CAD Design Agent
# ==========================================
PYCATIA_REFERENCE_CODE = '''\
from pycatia import catia
from pycatia.mec_mod_interfaces.part import Part
from pycatia.mec_mod_interfaces.body import Body
from pycatia.mec_mod_interfaces.hybrid_body import HybridBody
import os

# Initialize CATIA application
caa = catia()

# Create a new part document
documents = caa.documents
part_document = documents.add('Part')

# Get the part
part = part_document.part

# Get the main body
main_body = part.main_body

# Get the shape factory
shape_factory = part.shape_factory

# Define parameters for the HDPE core
outer_diameter = 100  # mm
inner_diameter = 90   # mm
length = 1000         # mm

# Create a sketch for the pipe profile
hybrid_shape_factory = part.hybrid_shape_factory
xy_plane = part.origin_elements.plane_xy

# Corrected line to get sketches collection
# Ensure the 'Geometrical Set.1' exists or create it if necessary
hybrid_bodies = part.hybrid_bodies
try:
    geometrical_set = hybrid_bodies.item('Geometrical Set.1')
except Exception:
    geometrical_set = hybrid_bodies.add()
    geometrical_set.name = 'Geometrical Set.1'

sketches = geometrical_set.hybrid_sketches
sketch = sketches.add(xy_plane)

# Open the sketch for editing
factory_2d = sketch.open_edition()

# Create the outer circle
outer_circle = factory_2d.create_circle(0, 0, outer_diameter / 2, 0, 0)

# Create the inner circle
inner_circle = factory_2d.create_circle(0, 0, inner_diameter / 2, 0, 0)

# Close the sketch
sketch.close_edition()

# Create a pad (extrusion) from the sketch
# Ensure the sketch is in the correct body
part.in_work_object = main_body
pad = shape_factory.add_new_pad(sketch, length)

# Update the part to reflect changes
part.update()

# Save the part with an absolute path
# Use os.path to ensure the path is correctly formatted
absolute_path = os.path.join(os.path.expanduser('~'), 'Documents', 'Material_Selection_Subsystem.CATPart')
part_document.save_as(absolute_path,overwrite=True)

# Close the document
# part_document.close()
'''

system_cad_prompt = (
    "You are an expert CAD/Mechanical Engineer. Given system requirements, a system architecture, "
    "and a specific module specification, define the physical CAD model parameters required for its implementation. "
    "CRITICAL: In the `pycatia_code` field, you MUST generate a complete, working `pycatia` python script that creates "
    "a simple, parametric CATPart representing the module based on the requirements and architecture. Ensure the code has "
    "NO markdown prefixes like ```python, just the raw code. The code must be runnable.\n\n"
    "CRITICAL: You MUST use the following code as reference for creating shapes, especially for sketches and geometrical sets:\n\n"
) + PYCATIA_REFERENCE_CODE

cad_prompt = ChatPromptTemplate.from_messages([
    ("system", system_cad_prompt),
    ("user", "Project Requirements: {requirements}\nArchitecture: {architecture}\nModule ID: {module_id}\nModule Specs: {module_specs}")
])

cad_agent = cad_prompt | llm.with_structured_output(CADModelSchema)

system_cad_fix_prompt = (
    "You are an expert CAD/Mechanical Engineer fixing a PyCatia script. You are given the original module specification, "
    "the current broken code, and the error message received when running it. CRITICAL: In the `pycatia_code` field, "
    "you MUST generate the complete, corrected `pycatia` python script. Ensure the code has NO markdown prefixes like "
    "```python, just the raw code. Fix the error described. Keep the rest of the generated parameters consistent.\n\n"
    "CRITICAL: You MUST use the following code as reference for creating shapes, especially for sketches and geometrical sets:\n\n"
) + PYCATIA_REFERENCE_CODE

cad_fix_prompt = ChatPromptTemplate.from_messages([
    ("system", system_cad_fix_prompt),
    ("user", "Module ID: {module_id}\nModule Specs: {module_specs}\nRequirements: {requirements}\nArchitecture: {architecture}\n\nBROKEN CODE:\n{current_code}\n\nERROR MESSAGE:\n{error_message}")
])

cad_fix_agent = cad_fix_prompt | llm.with_structured_output(CADModelSchema)

# ==========================================
# 4. Simulation Agent
# ==========================================
simulation_prompt = ChatPromptTemplate.from_messages([
    ("system", "You are an expert Validation Engineer. Given a CAD model, define a simulation study (e.g. FEA, CFD) to validate it."),
    ("user", "CAD Model ID: {cad_model_id}\nCAD Details: {cad_details}")
])
simulation_agent = simulation_prompt | llm.with_structured_output(SimulationSchema)

# ==========================================
# 5. Test Case Agent
# ==========================================
def get_test_case_agent(test_schema, test_type_description):
    """Dynamically creates a test generation agent for the right side of the V-Model."""
    prompt = ChatPromptTemplate.from_messages([
        ("system", f"You are an expert Test Engineer. Generate a comprehensive {test_type_description} test case to verify the given design artifact."),
        ("user", "Artifact ID: {artifact_id}\nArtifact Details: {artifact_details}")
    ])
    return prompt | llm.with_structured_output(test_schema)

acceptance_test_prompt = ChatPromptTemplate.from_messages([
    ("system", "You are an expert Test Engineer. Generate 3 to 4 comprehensive Acceptance test cases to verify the given design artifact. Return them as a list."),
    ("user", "Artifact ID: {artifact_id}\nArtifact Details: {artifact_details}")
])
acceptance_test_agent = acceptance_test_prompt | llm.with_structured_output(AcceptanceTestCaseListSchema)

system_test_agent = get_test_case_agent(SystemTestCaseSchema, "System Level")
integration_test_agent = get_test_case_agent(IntegrationTestCaseSchema, "Integration")
unit_test_agent = get_test_case_agent(UnitTestCaseSchema, "Unit")

# ==========================================
# Helper execution function
# ==========================================
def generate_requirement(project_id: int, user_input: str) -> RequirementListSchema:
    """Helper to run the requirements agent."""
    return requirements_agent.invoke({
        "project_id": project_id,
        "user_input": user_input
    })

def generate_acceptance_test(artifact_id: int, artifact_details: str) -> AcceptanceTestCaseListSchema:
    """Helper to run the acceptance test agent."""
    return acceptance_test_agent.invoke({
        "artifact_id": artifact_id,
        "artifact_details": artifact_details
    })

def generate_sbd_image(name: str, description: str) -> str:
    """Generate an SBD image using OpenAI DALL-E and save it locally."""
    prompt = f"A professional System Block Diagram (SBD) for a system architecture named '{name}'. Description: {description}. Minimalistic, blueprint style, clear blocks and connections, engineering aesthetic."
    try:
        response = openai_client.images.generate(
            model="gpt-image-2",
            prompt=prompt,
            size="1024x1024",
            quality="auto",
            n=1,
        )
        
        # Ensure static/architectures directory exists
        save_dir = os.path.join("static", "architectures")
        os.makedirs(save_dir, exist_ok=True)
        
        filename = f"arch_{uuid.uuid4().hex[:8]}.png"
        filepath = os.path.join(save_dir, filename)
        
        image_url = response.data[0].url
        b64_data = getattr(response.data[0], 'b64_json', None)
        
        if b64_data:
            import base64
            img_data = base64.b64decode(b64_data)
        elif image_url:
            img_data = requests.get(image_url).content
        else:
            print(f"Error: Neither URL nor base64 data found in image response. Response: {response.data[0]}")
            return ""
            
        with open(filepath, 'wb') as handler:
            handler.write(img_data)
            
        return f"/static/architectures/{filename}"
    except Exception as e:
        print(f"Error generating SBD image: {e}")
        return ""

def generate_architecture(project_id: int, all_requirements_details: str) -> SystemArchitectureSchema:
    arch = architecture_agent.invoke({
        "project_id": project_id,
        "all_requirements_details": all_requirements_details
    })
    
    # Generate SBD Image
    diagram_url = generate_sbd_image(arch.name, arch.description or "")
    if diagram_url:
        arch.diagram_url = diagram_url
        
    return arch

def generate_system_test(artifact_id: int, artifact_details: str) -> SystemTestCaseSchema:
    return system_test_agent.invoke({
        "artifact_id": artifact_id,
        "artifact_details": artifact_details
    })

def generate_module(architecture_id: int, architecture_details: str, module_focus: str) -> SystemModuleSchema:
    return module_agent.invoke({
        "architecture_id": architecture_id,
        "architecture_details": architecture_details,
        "module_focus": module_focus
    })

def generate_cad_model(module_id: int, module_specs: str, requirements: str, architecture: str) -> CADModelSchema:
    return cad_agent.invoke({
        "module_id": module_id,
        "module_specs": module_specs,
        "requirements": requirements,
        "architecture": architecture
    })

def fix_cad_model(module_id: int, module_specs: str, requirements: str, architecture: str, current_code: str, error_message: str) -> CADModelSchema:
    return cad_fix_agent.invoke({
        "module_id": module_id,
        "module_specs": module_specs,
        "requirements": requirements,
        "architecture": architecture,
        "current_code": current_code,
        "error_message": error_message
    })

def generate_integration_test(artifact_id: int, artifact_details: str) -> IntegrationTestCaseSchema:
    return integration_test_agent.invoke({
        "artifact_id": artifact_id,
        "artifact_details": artifact_details
    })

def generate_unit_test(artifact_id: int, artifact_details: str) -> UnitTestCaseSchema:
    return unit_test_agent.invoke({
        "artifact_id": artifact_id,
        "artifact_details": artifact_details
    })

def generate_simulation(cad_model_id: int, cad_details: str) -> SimulationSchema:
    return simulation_agent.invoke({
        "cad_model_id": cad_model_id,
        "cad_details": cad_details
    })

def conversational_chat(messages: list, project_status: str = 'Draft', context: str = ""):
    """A conversational agent for brainstorming before formalizing."""
    
    prompts_by_state = {
        'Draft': "You are an expert Systems Engineering Assistant. Help brainstorm and draft system requirements and acceptance test cases.",
        'Initial Design': "You are an expert Systems Architect. Help brainstorm system architectures and system test cases based on formalized requirements.",
        'Design Iteration': "You are an expert System Module & CAD Designer. Help brainstorm modules, CAD models, integration, and unit tests.",
        'Validation': "You are an expert Validation Engineer. Help brainstorm simulations and validation reports.",
        'Release': "You are an expert Release Manager. Help review overall system readiness."
    }
    
    system_prompt = prompts_by_state.get(project_status, "You are a helpful Systems Engineering Assistant.")
    
    if context:
        system_prompt += f"\n\nHere is the current state of the project's artifacts. Use this to inform your brainstorming and suggestions:\n{context}"
        
    system_prompt += " Format your output in Markdown. Keep your responses concise, professional, and focused on MBSE engineering criteria."
    
    prompt = ChatPromptTemplate.from_messages([
        ("system", system_prompt),
        MessagesPlaceholder(variable_name="messages")
    ])
    chain = prompt | llm
    return chain.invoke({"messages": messages})
