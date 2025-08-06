from typing import Dict
from oci.addons.adk import Toolkit, tool
import oci


class Compartments(Toolkit):
    @tool
    def list_compartments(self, name: str) -> Dict[str, str]:
        """
        Find a compartment by name and return its OCID.

        Args:
            name: The name of the compartment to find.
            
        Returns:
            Dictionary with compartment_id if found, or error message.
        """
        try:
            # Load config from default location (~/.oci/config)
            config = oci.config.from_file()
            identity_client = oci.identity.IdentityClient(config)

            # List compartments in the tenancy (including root)
            response = oci.pagination.list_call_get_all_results(
                identity_client.list_compartments,
                compartment_id=config["tenancy"],
                compartment_id_in_subtree=True,
                access_level="ANY")
            
            # Find compartment by name (case insensitive partial match)
            matching_compartments = [
                compartment for compartment in response.data 
                if name.lower() in compartment.name.lower() and compartment.lifecycle_state == 'ACTIVE'
            ]
            
            if matching_compartments:
                # Return the first match
                compartment = matching_compartments[0]
                return {
                    "compartment_id": compartment.id,
                    "compartment_name": compartment.name,
                    "success": True
                }
            else:
                return {
                    "error": f"Compartment containing '{name}' not found",
                    "success": False
                }
        
        except Exception as e:
            return {
                "error": f"Error searching compartments: {str(e)}",
                "success": False
            }
    
    @tool
    def resolve_compartment_name_to_ocid(self, name_or_ocid: str) -> Dict[str, str]:
        """
        Resolve compartment name to OCID, or return the OCID if already provided.
        
        Args:
            name_or_ocid: Compartment name or OCID
            
        Returns:
            Dictionary with resolved compartment information
        """
        # Check if it's already an OCID format
        if name_or_ocid.startswith('ocid1.compartment.'):
            return {
                "compartment_id": name_or_ocid,
                "was_resolved": False,
                "success": True
            }
        
        # Try to resolve by name
        result = self.list_compartments(name_or_ocid)
        if result.get("success"):
            return {
                "compartment_id": result["compartment_id"],
                "compartment_name": result["compartment_name"],
                "was_resolved": True,
                "success": True
            }
        
        return {
            "error": f"Could not resolve compartment '{name_or_ocid}'",
            "success": False
        }
