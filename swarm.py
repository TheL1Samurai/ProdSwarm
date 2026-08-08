import os
import operator
from typing import Annotated, Sequence, TypedDict, Literal
from dotenv import load_dotenv

from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.messages import BaseMessage, HumanMessage, AIMessage
from langgraph.graph import StateGraph, END
from langgraph.graph.message import add_messages
from pydantic import BaseModel, Field

load_dotenv()

# Initialize the LLM (Standard OpenAI)
llm = ChatOpenAI(
    api_key=os.environ.get("OPENAI_API_KEY"),
    model=os.environ.get("OPENAI_MODEL_NAME", "gpt-4o"),
    temperature=0.2
)

# ----------------------------------
# Shared State Definition
# ----------------------------------
class AgentState(TypedDict):
    messages: Annotated[Sequence[BaseMessage], operator.add]
    next: str

# ----------------------------------
# Factories
# ----------------------------------
def create_supervisor(llm, members: list[str], prompt_text: str):
    """Creates a routing supervisor for a specific swarm."""
    options = ["FINISH"] + members
    
    # We dynamically create a Pydantic model for routing based on members
    class Route(BaseModel):
        next_agent: str = Field(description=f"The next agent to act. Select one of: {options}")

    supervisor_prompt = ChatPromptTemplate.from_messages([
        ("system", prompt_text + "\nGiven the conversation, who should act next? If finished, route to FINISH."),
        MessagesPlaceholder(variable_name="messages"),
    ]).partial(options=str(options), members=", ".join(members))
    
    supervisor_agent = supervisor_prompt | llm.with_structured_output(Route)
    
    def supervisor_node(state: AgentState) -> dict:
        result = supervisor_agent.invoke(state)
        next_agent = result.next_agent
        # Guard rail for invalid routes
        if next_agent not in options:
            next_agent = "FINISH"
        return {"next": next_agent}
        
    return supervisor_node

def create_agent_node(agent_name: str, system_prompt: str, prefix_name: bool = True):
    """Creates a specialized worker node."""
    def node(state: AgentState) -> dict:
        prefix_instruction = f" Always prefix your final output message with your name, like '{agent_name}: '" if prefix_name else ""
        prompt = ChatPromptTemplate.from_messages([
            ("system", f"{system_prompt}\nYou are collaborating with a swarm of other agents. You can ask for feedback by explicitly mentioning them.{prefix_instruction}"),
            MessagesPlaceholder(variable_name="messages"),
        ])
        agent = prompt | llm
        result = agent.invoke(state)
        return {"messages": [AIMessage(content=result.content, name=agent_name)]}
    return node

def build_swarm_graph(name: str, members: list[str], member_nodes: dict, supervisor_prompt: str):
    """Compiles a StateGraph for a specific set of agents."""
    workflow = StateGraph(AgentState)
    
    # Add nodes
    supervisor_node = create_supervisor(llm, members, supervisor_prompt)
    workflow.add_node("Supervisor", supervisor_node)
    
    for member_name, node_func in member_nodes.items():
        workflow.add_node(member_name, node_func)
        workflow.add_edge(member_name, "Supervisor")
    
    # Add conditional edges from Supervisor
    routing_map = {member: member for member in members}
    routing_map["FINISH"] = END
    
    workflow.add_conditional_edges("Supervisor", lambda x: x["next"], routing_map)
    workflow.set_entry_point("Supervisor")
    return workflow.compile()


# ----------------------------------
# 1. Requirements Swarm (Draft Phase)
# ----------------------------------
req_members = ["RequirementsAgent", "AcceptanceTestAgent"]
req_nodes = {
    "RequirementsAgent": create_agent_node("RequirementsAgent", "You are an expert Systems Requirements Engineer. Draft formal MBSE requirements."),
    "AcceptanceTestAgent": create_agent_node("AcceptanceTestAgent", "You are a Test Engineer. Draft Acceptance Test Cases based on the requirements.")
}
requirements_swarm = build_swarm_graph(
    "RequirementsSwarm", 
    req_members, 
    req_nodes, 
    "You manage the 'Draft Phase' Swarm. Route to RequirementsAgent to draft specs, and AcceptanceTestAgent to verify testability."
)

# ----------------------------------
# 2. Initial Design Swarm
# ----------------------------------
design_members = ["ArchitectureAgent", "SystemTestAgent"]
design_nodes = {
    "ArchitectureAgent": create_agent_node("ArchitectureAgent", "You are a System Architect. Design high-level logical/physical architectures."),
    "SystemTestAgent": create_agent_node("SystemTestAgent", "You are a Test Engineer. Draft System Test Cases to verify the architecture.")
}
design_swarm = build_swarm_graph(
    "DesignSwarm", 
    design_members, 
    design_nodes, 
    "You manage the 'Initial Design Phase' Swarm. Route to ArchitectureAgent to design the system, and SystemTestAgent for test cases."
)

# ----------------------------------
# 3. Design Iterations Swarm
# ----------------------------------
iteration_members = ["ModuleAgent", "CADAgent", "IntegrationUnitTestAgent"]
iteration_nodes = {
    "ModuleAgent": create_agent_node("ModuleAgent", "You are a Systems Engineer. Break architectures into functional modules (Hardware/Software)."),
    "CADAgent": create_agent_node("CADAgent", "You are a CAD/Mechanical Engineer. Propose physical geometries, materials, and mass for modules. When asked for CAD models, generate the PyCatia Python code directly without any markdown formatting or prefix.", prefix_name=False),
    "IntegrationUnitTestAgent": create_agent_node("IntegrationUnitTestAgent", "You draft Integration and Unit tests for modules and CAD components.")
}
iteration_swarm = build_swarm_graph(
    "IterationSwarm", 
    iteration_members, 
    iteration_nodes, 
    "You manage the 'Design Iterations Phase' Swarm. This is highly iterative. Route between ModuleAgent, CADAgent, and IntegrationUnitTestAgent until designs are robust."
)

# ----------------------------------
# 4. Validation & Release Swarm
# ----------------------------------
val_members = ["SimulationAgent", "ValidationAgent"]
val_nodes = {
    "SimulationAgent": create_agent_node("SimulationAgent", "You run simulations (FEA, CFD, Thermal) on CAD models and report results."),
    "ValidationAgent": create_agent_node("ValidationAgent", "You are the final Validation Authority. Review simulation results against original requirements and sign-off for release.")
}
validation_swarm = build_swarm_graph(
    "ValidationSwarm", 
    val_members, 
    val_nodes, 
    "You manage the 'Validation and Release Phase' Swarm. Route to SimulationAgent to test designs, and ValidationAgent to sign-off on the release."
)


# Example usage runner
def run_phase_swarm(swarm_compiler, user_input: str):
    """Helper to run a specific phase swarm."""
    for s in swarm_compiler.stream({"messages": [HumanMessage(content=user_input)]}, {"recursion_limit": 15}):
        if "__end__" not in s:
            print(s)
            print("----")
