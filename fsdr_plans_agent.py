from typing import Dict, List, Optional, Any
from oci.addons.adk import tool
from oci.addons.adk import Toolkit, tool
from pydantic import ConfigDict
import oci
import re

config = oci.config.from_file()
disaster_recovery_client = oci.disaster_recovery.DisasterRecoveryClient(config)

class FSDRComprehensiveToolkit(Toolkit):
    
    def _is_ocid(self, identifier: str) -> bool:
        """Check if a string is a valid OCID format."""
        ocid_pattern = r'^ocid1\.[a-zA-Z0-9]+\.[a-zA-Z0-9-]+\.[a-zA-Z0-9-]+\.[a-zA-Z0-9]+$'
        return bool(re.match(ocid_pattern, identifier))
    
    def _normalize_region(self, region: str) -> str:
        """Normalize region names to proper OCI format."""
        region_mapping = {
            'ashburn': 'us-ashburn-1',
            'phoenix': 'us-phoenix-1',
            'chicago': 'us-chicago-1',
            'frankfurt': 'eu-frankfurt-1',
            'london': 'uk-london-1',
            'toronto': 'ca-toronto-1',
            'sydney': 'ap-sydney-1',
            'tokyo': 'ap-tokyo-1',
            'mumbai': 'ap-mumbai-1',
            'seoul': 'ap-seoul-1',
            'singapore': 'ap-singapore-1'
        }
        
        # If already in proper format, return as is
        if region.startswith('us-') or region.startswith('eu-') or region.startswith('ap-') or region.startswith('ca-') or region.startswith('uk-'):
            return region
            
        # Try to map from friendly name
        return region_mapping.get(region.lower(), region)
    
    def _resolve_protection_group_name_to_ocid(self, name_or_ocid: str, compartment_id: str, region: str) -> Optional[str]:
        """Resolve protection group name to OCID if it's not already an OCID."""
        # If it's already an OCID, return it
        if self._is_ocid(name_or_ocid):
            return name_or_ocid
            
        # Otherwise, search for it by display name
        try:
            protection_groups = self.list_protection_groups(compartment_id, region)
            for pg in protection_groups:
                if 'error' not in pg and pg.get('display_name', '').lower() == name_or_ocid.lower():
                    return pg['id']
            return None
        except Exception:
            return None
    @tool
    def list_protection_groups(self, compartment_id: str, region: str) -> List[Dict[str, Any]]:
        """
        List available DR protection groups in a compartment and region.
        Use this method when you need to see what protection groups are available for creating DR plans.
        This is NOT for listing DR plans - use list_dr_plans for that purpose.
        
        Args:
            compartment_id: Compartment OCID to search for protection groups
            region: Region to search in (e.g., us-ashburn-1, us-phoenix-1)
            
        Returns:
            List of dictionaries containing protection group details
        """
        try:
            config = oci.config.from_file()
            config["region"] = region
            disaster_recovery_client = oci.disaster_recovery.DisasterRecoveryClient(config)
            list_dr_protection_groups_response = disaster_recovery_client.list_dr_protection_groups(compartment_id=compartment_id)
            
            protection_groups = []
            for pg in list_dr_protection_groups_response.data.items:
                pg_info = {
                    "id": pg.id,
                    "display_name": pg.display_name,
                    "role": pg.role if hasattr(pg, 'role') else 'UNASSIGNED',
                    "lifecycle_state": pg.lifecycle_state,
                    "compartment_id": pg.compartment_id,
                    "peer_id": pg.peer_id if hasattr(pg, 'peer_id') and pg.peer_id else None,
                    "peer_region": pg.peer_region if hasattr(pg, 'peer_region') and pg.peer_region else None
                }
                protection_groups.append(pg_info)
            
            return protection_groups
            
        except Exception as e:
            return [{
                "error": f"Error listing protection groups: {str(e)}"
            }]
    @tool
    def associate_protection_group (self,region:str ,role: str, peer_id:str, peer_region:str, dr_protection_group_id:str) -> List[Dict[str,Any]]:
        """
        Associate DR Protection group with its peer id. 
        Use this method to associate 2 DR Protection group with roles as Primary and secondary. 

        Args: 
        role : PRIMARY or SECONDARY 
        peer_id: peer DR Protection group OCID 
        peer_region: Region to where peer DR Protection id is in (e.g., us-ashburn-1, us-phoenix-1 etc)
        region: Region to search in (e.g., us-ashburn-1, us-phoenix-1)
        dr_protection_group_id: OCID of the current dr protection group id. 

        Returns: 
            Associated 2 dr protection group ids. 
        """
        try: 
            config = oci.config.from_file()
            config["region"] = region
            disaster_recovery_client = oci.disaster_recovery.DisasterRecoveryClient(config)
            associate_dr_protection_group_response = disaster_recovery_client.associate_dr_protection_group(
            associate_dr_protection_group_details=oci.disaster_recovery.models.AssociateDrProtectionGroupDetails(
                role=role,
                peer_id=peer_id,
                peer_region=peer_region),
                dr_protection_group_id=dr_protection_group_id)
            return associate_dr_protection_group_response.headers
        except Exception as e:
            return [{
                "error": f"Error associating dr protection groups: {str(e)}"
            }]
    
    @tool
    def smart_associate_protection_groups(self, 
                                        primary_group: str, 
                                        primary_region: str, 
                                        secondary_group: str, 
                                        secondary_region: str, 
                                        compartment_id: str) -> List[Dict[str, Any]]:
        """
        Intelligently associate DR protection groups by resolving names to OCIDs automatically.
        This method handles both display names and OCIDs, automatically resolving as needed.
        
        Args:
            primary_group: Primary DR protection group (name or OCID)
            primary_region: Region of primary group (e.g., 'ashburn' or 'us-ashburn-1')
            secondary_group: Secondary DR protection group (name or OCID)
            secondary_region: Region of secondary group (e.g., 'phoenix' or 'us-phoenix-1')
            compartment_id: Compartment OCID to search in
            
        Returns:
            Result of association operation with detailed information
        """
        try:
            # Normalize regions
            primary_region = self._normalize_region(primary_region)
            secondary_region = self._normalize_region(secondary_region)
            
            # Resolve primary group name to OCID
            primary_ocid = self._resolve_protection_group_name_to_ocid(primary_group, compartment_id, primary_region)
            if not primary_ocid:
                # List available groups in primary region for user reference
                available_primary = self.list_protection_groups(compartment_id, primary_region)
                return [{
                    "error": f"Primary protection group '{primary_group}' not found in region {primary_region}",
                    "available_groups_in_primary_region": available_primary,
                    "suggestion": "Please check the protection group name and ensure it exists in the specified region"
                }]
            
            # Resolve secondary group name to OCID
            secondary_ocid = self._resolve_protection_group_name_to_ocid(secondary_group, compartment_id, secondary_region)
            if not secondary_ocid:
                # List available groups in secondary region for user reference
                available_secondary = self.list_protection_groups(compartment_id, secondary_region)
                return [{
                    "error": f"Secondary protection group '{secondary_group}' not found in region {secondary_region}",
                    "available_groups_in_secondary_region": available_secondary,
                    "suggestion": "Please check the protection group name and ensure it exists in the specified region"
                }]
            
            # Perform the association
            result = self.associate_protection_group(
                region=primary_region,
                role="PRIMARY",
                peer_id=secondary_ocid,
                peer_region=secondary_region,
                dr_protection_group_id=primary_ocid
            )
            
            if result and len(result) > 0 and 'error' in result[0]:
                # If association failed, provide helpful context
                primary_groups = self.list_protection_groups(compartment_id, primary_region)
                secondary_groups = self.list_protection_groups(compartment_id, secondary_region)
                
                return [{
                    "error": result[0]['error'],
                    "attempted_association": {
                        "primary_group": {"name": primary_group, "ocid": primary_ocid, "region": primary_region},
                        "secondary_group": {"name": secondary_group, "ocid": secondary_ocid, "region": secondary_region}
                    },
                    "troubleshooting": {
                        "primary_region_groups": primary_groups,
                        "secondary_region_groups": secondary_groups,
                        "common_issues": [
                            "Check if you have proper permissions for both regions",
                            "Ensure protection groups exist and are in ACTIVE state",
                            "Verify that groups are not already associated with other peers",
                            "Confirm compartment access in both regions"
                        ]
                    }
                }]
            
            return [{
                "success": "Protection groups associated successfully",
                "association_details": {
                    "primary_group": {"name": primary_group, "ocid": primary_ocid, "region": primary_region, "role": "PRIMARY"},
                    "secondary_group": {"name": secondary_group, "ocid": secondary_ocid, "region": secondary_region, "role": "SECONDARY"}
                },
                "result": result
            }]
            
        except Exception as e:
            return [{
                "error": f"Unexpected error during smart association: {str(e)}",
                "suggestion": "Please check your OCI configuration and permissions"
            }]
    
    @tool
    def ask_for_missing_info(self, missing_info: str, context: str = "") -> Dict[str, str]:
        """
        Interactive method to request missing information from the user.
        
        Args:
            missing_info: Description of what information is needed
            context: Additional context about why the information is needed
            
        Returns:
            Information request formatted for user interaction
        """
        return {
            "request_type": "missing_information",
            "message": f"I need additional information: {missing_info}",
            "context": context if context else "This information is required to complete the operation.",
            "action_needed": "Please provide the requested information to continue."
        }
    
    @tool
    def get_protection_group_suggestions(self, compartment_id: str, search_term: str = "") -> List[Dict[str, Any]]:
        """
        Get suggestions for protection groups across all regions, optionally filtered by search term.
        
        Args:
            compartment_id: Compartment OCID to search in
            search_term: Optional search term to filter results
            
        Returns:
            List of protection groups across regions with suggestions
        """
        regions_to_check = ['us-ashburn-1', 'us-phoenix-1', 'us-chicago-1']
        all_suggestions = []
        
        for region in regions_to_check:
            try:
                groups = self.list_protection_groups(compartment_id, region)
                for group in groups:
                    if 'error' not in group:
                        if not search_term or search_term.lower() in group.get('display_name', '').lower():
                            group['suggestion_region'] = region
                            all_suggestions.append(group)
            except Exception:
                continue
        
        return all_suggestions if all_suggestions else [{
            "message": "No protection groups found",
            "suggestion": "You may need to create protection groups first or check your compartment permissions"
        }]
        