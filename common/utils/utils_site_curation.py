from sqlalchemy import select, update, and_
from sqlalchemy.orm import Session
from datetime import datetime, timezone
import logging
from typing import List, Dict, Any


from common.sqlalchemy_models.sites.site import KitsaSite
from common.sqlalchemy_models.sites.curation import (
    SiteCurationMaster, 
    SiteCurationVisibility, 
    CurationStatus, 
    CurationVerificationStatus
)

logger = logging.getLogger(__name__)


async def delete_sites_without_approval(db: Session, site_ids: List[int], reason: str, deleted_by: int) -> Dict[str, Any]:
    """
    Delete multiple sites immediately without approval workflow (for admin/legacy use)
    
    Args:
        db: Database session
        site_ids: List of site IDs to delete
        reason: Reason for deletion
        deleted_by: User ID performing the deletion
        
    Returns:
        dict: Result dictionary with success status and details
    """
    try:
        successful_deletions = []
        failed_deletions = []
        
        for site_id in site_ids:
            try:
                # Find the site and get its kitsa_id
                site_query = select(KitsaSite).where(KitsaSite.id == site_id)
                site_result = await db.execute(site_query)
                site = site_result.scalar_one_or_none()
                
                if not site:
                    failed_deletions.append({
                        "site_id": site_id,
                        "error": f"Site with ID {site_id} not found"
                    })
                    continue
                
                kitsa_id = site.kitsa_id
                profile_id = site.profile_id
                
                # Update SiteCurationMaster action_type to DELETED
                update_master_stmt = (
                    update(SiteCurationMaster)
                    .where(SiteCurationMaster.kitsa_id == kitsa_id)
                    .values(action_type=CurationStatus.DELETED)
                )
                await db.execute(update_master_stmt)
                
                # Set existing SiteCurationVisibility records to is_current = False
                update_visibility_stmt = (
                    update(SiteCurationVisibility)
                    .where(
                        and_(
                            SiteCurationVisibility.kitsa_id == kitsa_id,
                            SiteCurationVisibility.is_current == True
                        )
                    )
                    .values(is_current=False)
                )
                await db.execute(update_visibility_stmt)
                
                # Add new SiteCurationVisibility record with is_visible = False
                new_visibility = SiteCurationVisibility(
                    kitsa_id=kitsa_id,
                    is_visible=False,
                    is_current=True,
                    change_reason=reason,
                    status=CurationVerificationStatus.APPROVED
                )
                db.add(new_visibility)
                
                # Delete the KitsaSite record
                await db.delete(site)
                
                successful_deletions.append({
                    "site_id": site_id,
                    "kitsa_id": kitsa_id,
                    "profile_id": profile_id
                })
                
                logger.info(f"Successfully deleted site {site_id} (kitsa_id: {kitsa_id}) by user {deleted_by}")
                
            except Exception as e:
                failed_deletions.append({
                    "site_id": site_id,
                    "error": f"Error processing site {site_id}: {str(e)}"
                })
                logger.error(f"Error deleting site {site_id}: {str(e)}")
        
        return {
            "success": len(successful_deletions) > 0,
            "message": f"Deleted {len(successful_deletions)} sites, {len(failed_deletions)} failed",
            "successful_deletions": successful_deletions,
            "failed_deletions": failed_deletions,
            "total_requested": len(site_ids),
            "total_successful": len(successful_deletions),
            "total_failed": len(failed_deletions)
        }
        
    except Exception as e:
        logger.error(f"Error in delete_sites_without_approval: {str(e)}")
        return {
            "success": False,
            "error": f"Database error: {str(e)}"
        }



def rename_site_with_curation():
    pass

def merge_sites_with_curation():
    pass