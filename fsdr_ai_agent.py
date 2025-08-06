from oci.addons.adk import Agent, AgentClient
from fsdr_plans_agent import FSDRComprehensiveToolkit
from compartments import Compartments
import json
from typing import Dict, Any, Optional


# Configuration
auth_type = "api_key"
profile = "digital04"
region = "us-chicago-1"
agent_endpoint_id = "ocid1.genaiagentendpoint.oc1.us-chicago-1.amaaaaaamsjcvoqamjxxsovyxwsplf7pnquybpqwkxizoxi3xpto3wjwmsvq"
knowledge_base_id = "ocid1.genaiagentknowledgebase.oc1.us-chicago-1.amaaaaaamsjcvoqatncopxg5fnuboj4urhxc7x7vmgqrfeycppn6pltto4hq"

def interactive_session():
    client = AgentClient(
        auth_type=auth_type,
        profile=profile,
        region=region
    )

    # Agent endpoint ID from configuration
    agent = Agent(
        client=client,
        agent_endpoint_id=agent_endpoint_id,
        instructions="""
        You are an Oracle Cloud Infrastructure (OCI) Full Stack Disaster Recovery (FSDR) Interactive Assistant.

        **Your Role:**
        - Help users manage DR Protection Groups and DR Plans interactively
        - Automatically resolve names to OCIDs when needed
        - Provide intelligent error recovery and suggestions
        - Guide users through DR workflows step by step with minimal friction

        **CRITICAL: Smart Association Workflow**
        When users request protection group associations:
        1. ALWAYS use smart_associate_protection_groups() method first
        2. This method automatically handles name-to-OCID resolution
        3. If it fails, it provides comprehensive troubleshooting information
        4. Only fall back to manual methods if the user explicitly requests it

        **Smart Information Handling:**
        - When user provides compartment names, automatically resolve them to OCIDs using resolve_compartment_name_to_ocid()
        - Protection group names are automatically resolved to OCIDs by smart_associate_protection_groups()
        - Region names are automatically normalized (ashburn -> us-ashburn-1, phoenix -> us-phoenix-1, etc.)
        - If information is missing, ask the user conversationally using ask_for_missing_info()

        **Method Selection Guidelines:**
        - For associating protection groups: ALWAYS use smart_associate_protection_groups() first
        - For listing protection groups across regions: use get_protection_group_suggestions()
        - For listing all DR plans in a compartment: use list_all_dr_plans_in_compartment()
        - For specific protection group plans: use list_dr_plans()
        - For resolving compartment names: use resolve_compartment_name_to_ocid()

        **Intelligent Error Recovery:**
        - When operations fail, automatically attempt to diagnose the issue
        - Provide available resources and suggestions
        - If resources don't exist, list what's available in relevant regions
        - If permissions are insufficient, provide guidance on requirements
        - Continue the session with remediation steps rather than just failing

        **Conversational Guidelines:**
        - Be proactive in resolving issues
        - When asking for missing information, explain why you need it and provide examples
        - If an operation fails, immediately suggest next steps
        - Use the session context to avoid asking for the same information repeatedly
        - Always provide actionable guidance

        **Session Continuity:**
        - Remember information provided earlier in the session
        - When errors occur, automatically try alternative approaches
        - If resources aren't found, show what's available and ask for clarification
        - Maintain context throughout the conversation to minimize user friction

        **Examples of Smart Behavior:**
        - User: "associate iad-drpg as primary with phx-drpg in phoenix"
        - You should: Extract the names, infer regions, use smart_associate_protection_groups()
        - If it fails: Show available groups, ask for correct names or compartment info
        - Continue helping until the task is complete

        Map regions as: ashburn->us-ashburn-1, phoenix->us-phoenix-1, chicago->us-chicago-1
        """,
        tools=[FSDRComprehensiveToolkit(), Compartments()]
    )
    agent.setup()

    print("==================== Interactive OCI FSDR Session ====================")
    print("Session started. You can converse with the DR Assistant. To end the session, type 'bye' or 'exit'.\n")
    session_instructions = (
        "Session Instructions:\n"
        "- This session will persist and allow you to execute multiple operations interactively.\n"
        "- You may issue any FSDR or DR Protection Group commands at any time.\n"
        "- If you need help, type 'help'.\n"
        "- The session will remain active until you type 'bye' or 'exit'.\n"
    )
    print(session_instructions)

    # Session state for self-rectification
    session_state = {
        "last_request": None,
        "retry_count": 0,
        "max_retries": 3,
        "context": {}
    }
    
    def parse_remote_response(remote_response: str) -> Dict[str, Any]:
        """Parse remote agent response and extract actionable information."""
        try:
            # Try to parse as JSON first
            if remote_response.strip().startswith('{'):
                return json.loads(remote_response)
            else:
                # Parse as plain text and extract key information
                return {
                    "type": "text",
                    "content": remote_response,
                    "requires_action": "error" in remote_response.lower() or "missing" in remote_response.lower()
                }
        except json.JSONDecodeError:
            return {
                "type": "text",
                "content": remote_response,
                "requires_action": "error" in remote_response.lower() or "missing" in remote_response.lower()
            }
    
    def self_rectify_from_response(parsed_response: Dict[str, Any], original_request: str) -> Optional[str]:
        """Attempt to self-rectify based on remote agent response."""
        if not parsed_response.get("requires_action", False):
            return None
            
        content = parsed_response.get("content", "")
        
        # Check for common error patterns and generate corrective actions
        if "compartment" in content.lower() and "not found" in content.lower():
            return "list_compartments() to get available compartments"
        elif "protection group" in content.lower() and "not found" in content.lower():
            return "list_protection_groups() to get available protection groups"
        elif "missing" in content.lower() and "region" in content.lower():
            return "Please specify a valid region (us-ashburn-1, us-phoenix-1, etc.)"
        elif "authentication" in content.lower() or "permission" in content.lower():
            return "Check OCI configuration and permissions"
        elif "invalid" in content.lower() and "ocid" in content.lower():
            return "Verify the OCID format and try listing available resources"
        
        return None
    
    def handle_remote_response(remote_response: str, original_request: str = None):
        """Process and act on a response from a remote agent with self-rectification."""
        print(f"\n🔄 Processing remote agent response...")
        
        parsed_response = parse_remote_response(remote_response)
        
        if parsed_response.get("requires_action", False):
            print(f"⚠️  Issue detected in remote response: {parsed_response['content']}")
            
            # Attempt self-rectification
            corrective_action = self_rectify_from_response(parsed_response, original_request or session_state["last_request"])
            
            if corrective_action and session_state["retry_count"] < session_state["max_retries"]:
                print(f"🔧 Attempting self-rectification: {corrective_action}")
                session_state["retry_count"] += 1
                
                # Execute corrective action through the agent
                try:
                    corrective_response = agent.run(corrective_action)
                    print(f"✅ Corrective action completed:")
                    if hasattr(corrective_response, "pretty_print"):
                        corrective_response.pretty_print()
                    else:
                        print(corrective_response)
                        
                    # Try original request again if corrective action was successful
                    if original_request or session_state["last_request"]:
                        print(f"🔄 Retrying original request...")
                        retry_response = agent.run(original_request or session_state["last_request"])
                        if hasattr(retry_response, "pretty_print"):
                            retry_response.pretty_print()
                        else:
                            print(retry_response)
                            
                except Exception as e:
                    print(f"❌ Corrective action failed: {str(e)}")
            else:
                if session_state["retry_count"] >= session_state["max_retries"]:
                    print(f"❌ Maximum retry attempts ({session_state['max_retries']}) reached. Manual intervention required.")
                else:
                    print(f"❌ No automatic correction available. Manual intervention required.")
        else:
            print(f"✅ Remote response processed successfully: {parsed_response['content']}")
        
        # Reset retry count on successful processing
        if not parsed_response.get("requires_action", False):
            session_state["retry_count"] = 0

    def receive_remote_response() -> Optional[str]:
        """Simulate receiving a response from a remote agent.
        In a real implementation, this would be replaced with actual
        communication logic (websockets, API calls, message queues, etc.)
        """
        # This is a placeholder - replace with actual remote communication
        import random
        
        # Simulate different types of remote responses
        sample_responses = [
            None,  # No remote response
            "Operation completed successfully",
            "Error: Compartment not found. Please check the compartment ID.",
            "Missing required parameter: region",
            "Authentication failed. Please check your credentials.",
            '{"status": "error", "message": "Protection group not found", "requires_action": true}'
        ]
        
        # 30% chance of receiving a remote response
        if random.random() < 0.3:
            return random.choice(sample_responses[1:])  # Exclude None
        return None
    
    while True:
        try:
            input_text = input("You: ").strip()
            if input_text.lower() in ["bye", "exit"]:
                print("Session ending. Goodbye!")
                break
            if input_text.lower() == "help":
                print("You can instruct the assistant about FSDR protection groups, DR plans, or ask for example commands.")
                continue
            
            # Special command to simulate remote response
            if input_text.startswith("simulate_remote:"):
                remote_msg = input_text.replace("simulate_remote:", "").strip()
                handle_remote_response(remote_msg, session_state["last_request"])
                continue
            
            # Store the current request for potential retry
            session_state["last_request"] = input_text
            
            # Execute the agent request
            response = agent.run(input_text)
            
            # Check for remote response (in real implementation, this would be event-driven)
            remote_response = receive_remote_response()
            if remote_response:
                handle_remote_response(remote_response, input_text)
            
            # Display the main response
            if hasattr(response, "pretty_print"):
                response.pretty_print()
            else:
                print(response)
                
        except (KeyboardInterrupt, EOFError):
            print("\nSession interrupted. Goodbye!")
            break
        except Exception as e:
            print(f"An error occurred: {str(e)}")
            # Handle errors with potential remote response
            error_remote_response = receive_remote_response()
            if error_remote_response:
                handle_remote_response(error_remote_response, session_state["last_request"])

if __name__ == "__main__":
    interactive_session()
