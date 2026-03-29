from sqlalchemy import select, update, and_, or_, delete, func, text
from sqlalchemy.orm import Session
from datetime import datetime, timezone
import logging
from typing import List, Dict, Any, Optional, Union
from decimal import Decimal
from collections import defaultdict

from common.sqlalchemy_models.sites.site import KitsaSite, KitsaSiteNameLocation, KitsaCtGovSiteMapping
from common.sqlalchemy_models.sites.helpers import SiteConditions, SiteSponsors
from common.sqlalchemy_models.sites.metrics import SiteStatistics
from common.sqlalchemy_models.my_trials.site_selection.my_site_selection import MySiteSelectionSites
from common.sqlalchemy_models.sites.curation import (
    SiteCurationMaster, 
    SiteCurationVisibility, 
    SiteCurationName,
    SiteCurationLocation,
    SiteCurationCoordinates,
    SiteCurationMerge,
    CurationStatus, 
    CurationVerificationStatus
)
from common.sqlalchemy_models.ctgov_clone import Facilities, Conditions, Sponsors, Studies
from common.models.site_models import SiteStatusManager

logger = logging.getLogger(__name__)


def rank_entities_by_trial_count(
    entities: List[Dict], 
    name_key: str,
    trial_count_key: str = "trial_count"
) -> List[str]:
    """
    Sort entities by trial count (descending) and return sorted names.
    
    Deduplicates entities by name, keeping the highest trial count.
    Used by both batch processing and individual site recalculation.
    
    Args:
        entities: List of entity dicts with name and trial_count
        name_key: Key to extract entity name from dict
        trial_count_key: Key to extract trial count from dict
        
    Returns:
        List of entity names sorted by trial count (highest first)
        
    Example:
        >>> entities = [
        ...     {"name": "Cancer", "trial_count": 25},
        ...     {"name": "Diabetes", "trial_count": 15},
        ...     {"name": "Cancer", "trial_count": 20},  # duplicate, lower count
        ... ]
        >>> rank_entities_by_trial_count(entities, "name")
        ["Cancer", "Diabetes"]  # Cancer kept with count 25, sorted by count
    """
    entity_dict = {}
    for entity in entities:
        name = entity.get(name_key)
        if not name:  # Skip entities with missing names
            continue
        trial_count = entity.get(trial_count_key, 0)
        # Keep highest trial count for each name
        if name not in entity_dict or trial_count > entity_dict[name]:
            entity_dict[name] = trial_count
    
    # Sort by trial count (descending) and extract names
    sorted_entities = sorted(entity_dict.items(), key=lambda x: x[1], reverse=True)
    return [name for name, _ in sorted_entities]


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
                try:
                    await db.delete(site)
                    await db.flush()  # Ensure the delete is executed
                except Exception as delete_error:
                    logger.error(f"Failed to delete KitsaSite record {site_id}: {delete_error}")
                    raise delete_error
                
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


async def bulk_delete_sites_without_approval(db: Session, site_ids: List[int], reason: str, deleted_by: int) -> Dict[str, Any]:
    """
    Bulk delete multiple sites immediately without approval workflow (optimized for performance)
    Uses bulk SQL operations instead of processing sites one-by-one
    
    TRANSACTION SAFETY: All-or-nothing approach - if ANY operation fails, the entire batch is rolled back.
    This ensures database consistency and prevents partial deletions.
    
    Args:
        db: Database session
        site_ids: List of site IDs to delete
        reason: Reason for deletion
        deleted_by: User ID performing the deletion
        
    Returns:
        dict: Result dictionary with success status and details
    """
    try:
        if not site_ids:
            return {
                "success": False,
                "error": "No site IDs provided"
            }
        
        current_time = datetime.now(timezone.utc)
        
        # 1. Get all sites in one query
        sites_query = select(KitsaSite).where(KitsaSite.id.in_(site_ids))
        sites_result = await db.execute(sites_query)
        sites = sites_result.scalars().all()
        
        # Map site_id to site object for tracking
        sites_by_id = {site.id: site for site in sites}
        found_site_ids = set(sites_by_id.keys())
        missing_site_ids = set(site_ids) - found_site_ids
        
        # Build failed deletions list for missing sites
        failed_deletions = [
            {
                "site_id": site_id,
                "error": f"Site with ID {site_id} not found"
            }
            for site_id in missing_site_ids
        ]
        
        if not sites:
            return {
                "success": False,
                "error": f"None of the provided sites found",
                "total_requested": len(site_ids),
                "total_successful": 0,
                "total_failed": len(site_ids),
                "failed_deletions": failed_deletions
            }
        
        # If some sites are missing, fail the entire operation (all-or-nothing)
        if missing_site_ids:
            logger.error(f"Cannot delete batch: {len(missing_site_ids)} sites not found: {sorted(missing_site_ids)}")
            return {
                "success": False,
                "error": f"{len(missing_site_ids)} sites not found: {sorted(list(missing_site_ids)[:5])}{'...' if len(missing_site_ids) > 5 else ''}",
                "total_requested": len(site_ids),
                "total_successful": 0,
                "total_failed": len(site_ids),
                "failed_deletions": failed_deletions
            }
        
        # Extract kitsa_ids for bulk operations
        kitsa_ids = [site.kitsa_id for site in sites]
        
        # ALL OPERATIONS BELOW ARE ATOMIC - if any fail, the entire transaction rolls back
        
        # 2. Bulk update SiteCurationMaster to DELETED
        update_master_stmt = (
            update(SiteCurationMaster)
            .where(SiteCurationMaster.kitsa_id.in_(kitsa_ids))
            .values(action_type=CurationStatus.DELETED)
        )
        master_result = await db.execute(update_master_stmt)
        logger.info(f"Updated {master_result.rowcount} SiteCurationMaster records to DELETED status")
        
        # 3. Bulk set existing SiteCurationVisibility records to is_current = False
        update_visibility_stmt = (
            update(SiteCurationVisibility)
            .where(
                and_(
                    SiteCurationVisibility.kitsa_id.in_(kitsa_ids),
                    SiteCurationVisibility.is_current == True
                )
            )
            .values(is_current=False)
        )
        visibility_result = await db.execute(update_visibility_stmt)
        logger.info(f"Updated {visibility_result.rowcount} SiteCurationVisibility records to is_current=False")
        
        # 4. Bulk add new SiteCurationVisibility records
        new_visibility_records = [
            SiteCurationVisibility(
                kitsa_id=site.kitsa_id,
                is_visible=False,
                is_current=True,
                change_reason=reason,
                status=CurationVerificationStatus.APPROVED,
                created_at=current_time,
                updated_at=current_time
            )
            for site in sites
        ]
        db.add_all(new_visibility_records)
        logger.info(f"Created {len(new_visibility_records)} new SiteCurationVisibility records")
        
        # 5. Bulk delete KitsaSite records
        delete_sites_stmt = delete(KitsaSite).where(KitsaSite.id.in_(found_site_ids))
        delete_result = await db.execute(delete_sites_stmt)
        sites_deleted = delete_result.rowcount
        
        # Verify all sites were deleted
        if sites_deleted != len(sites):
            error_msg = f"Expected to delete {len(sites)} sites but only deleted {sites_deleted}"
            logger.error(error_msg)
            raise Exception(error_msg)
        
        logger.info(f"Deleted {sites_deleted} KitsaSite records")
        
        # Flush to ensure all operations are executed before we declare success
        await db.flush()
        
        # CRITICAL VERIFICATION: Query database to ensure consistency before commit
        # 1. Verify all SiteCurationMaster records are marked as DELETED
        verify_master_query = (
            select(func.count(SiteCurationMaster.id))
            .where(
                and_(
                    SiteCurationMaster.kitsa_id.in_(kitsa_ids),
                    SiteCurationMaster.action_type != CurationStatus.DELETED
                )
            )
        )
        master_not_deleted_result = await db.execute(verify_master_query)
        master_not_deleted_count = master_not_deleted_result.scalar()
        
        if master_not_deleted_count > 0:
            error_msg = f"VERIFICATION FAILED: {master_not_deleted_count} SiteCurationMaster records are not marked as DELETED"
            logger.error(error_msg)
            raise Exception(error_msg)
        
        logger.info(f"Verified: All {len(kitsa_ids)} SiteCurationMaster records are marked as DELETED")
        
        # 2. Verify all KitsaSite records are deleted
        verify_sites_query = (
            select(func.count(KitsaSite.id))
            .where(KitsaSite.id.in_(found_site_ids))
        )
        remaining_sites_result = await db.execute(verify_sites_query)
        remaining_sites_count = remaining_sites_result.scalar()
        
        if remaining_sites_count > 0:
            error_msg = f"VERIFICATION FAILED: {remaining_sites_count} KitsaSite records still exist after deletion"
            logger.error(error_msg)
            raise Exception(error_msg)
        
        logger.info(f"Verified: All {len(found_site_ids)} KitsaSite records are deleted")
        
        # 3. Verify all new SiteCurationVisibility records are created with is_visible=False
        verify_visibility_query = (
            select(func.count(SiteCurationVisibility.id))
            .where(
                and_(
                    SiteCurationVisibility.kitsa_id.in_(kitsa_ids),
                    SiteCurationVisibility.is_current == True,
                    SiteCurationVisibility.is_visible == False
                )
            )
        )
        visibility_count_result = await db.execute(verify_visibility_query)
        visibility_count = visibility_count_result.scalar()
        
        if visibility_count != len(kitsa_ids):
            error_msg = f"VERIFICATION FAILED: Expected {len(kitsa_ids)} visibility records, found {visibility_count}"
            logger.error(error_msg)
            raise Exception(error_msg)
        
        logger.info(f"Verified: All {visibility_count} SiteCurationVisibility records created with is_visible=False")
        
        # All verifications passed - safe to commit
        logger.info("All verifications passed - batch is consistent and ready for commit")
        
        # Build successful deletions list
        successful_deletions = [
            {
                "site_id": site.id,
                "kitsa_id": site.kitsa_id,
                "profile_id": site.profile_id
            }
            for site in sites
        ]
        
        logger.info(f"Bulk deleted {sites_deleted} sites successfully by user {deleted_by}")
        
        return {
            "success": True,
            "message": f"Bulk deleted {len(successful_deletions)} sites successfully",
            "successful_deletions": successful_deletions,
            "failed_deletions": [],
            "total_requested": len(site_ids),
            "total_successful": len(successful_deletions),
            "total_failed": 0,
            "sites_deleted": sites_deleted
        }
        
    except Exception as e:
        logger.error(f"Error in bulk_delete_sites_without_approval: {str(e)}")
        logger.error(f"Transaction will be rolled back - no sites deleted")
        return {
            "success": False,
            "error": f"Database error: {str(e)}",
            "total_requested": len(site_ids),
            "total_successful": 0,
            "total_failed": len(site_ids)
        }


async def bulk_update_site_locations_without_approval(
    db: Session, 
    site_locations: List[Dict[str, Union[int, str, None]]], 
    reason: str = "Location updated", 
    updated_by: int = None
) -> Dict[str, Any]:
    """
    Bulk update locations for multiple sites immediately without approval workflow (optimized for performance)
    Uses bulk SQL operations instead of processing sites one-by-one
    
    TRANSACTION SAFETY: All-or-nothing approach - if ANY operation fails, the entire batch is rolled back.
    This ensures database consistency and prevents partial updates.
    
    Args:
        db: Database session
        site_locations: List of dictionaries with site_id and location data (city, state, etc.)
        reason: Reason for location update
        updated_by: User ID performing the update
        
    Returns:
        dict: Result dictionary with success status and details
    """
    try:
        if not site_locations:
            return {
                "success": False,
                "error": "No site locations provided"
            }
        
        current_time = datetime.now(timezone.utc)
        
        # Extract all site_ids
        site_ids = [loc["site_id"] for loc in site_locations]
        
        # 1. Get all sites in one query
        sites_query = select(KitsaSite).where(KitsaSite.id.in_(site_ids))
        sites_result = await db.execute(sites_query)
        sites = sites_result.scalars().all()
        
        # Map site_id to site object for tracking
        sites_by_id = {site.id: site for site in sites}
        found_site_ids = set(sites_by_id.keys())
        missing_site_ids = set(site_ids) - found_site_ids
        
        # Build failed updates list for missing sites
        failed_updates = [
            {
                "site_id": site_id,
                "error": f"Site with ID {site_id} not found"
            }
            for site_id in missing_site_ids
        ]
        
        if not sites:
            return {
                "success": False,
                "error": f"None of the provided sites found",
                "total_requested": len(site_locations),
                "total_successful": 0,
                "total_failed": len(site_locations),
                "failed_updates": failed_updates
            }
        
        # If some sites are missing, fail the entire operation (all-or-nothing)
        if missing_site_ids:
            logger.error(f"Cannot update batch: {len(missing_site_ids)} sites not found: {sorted(missing_site_ids)}")
            return {
                "success": False,
                "error": f"{len(missing_site_ids)} sites not found: {sorted(list(missing_site_ids)[:5])}{'...' if len(missing_site_ids) > 5 else ''}",
                "total_requested": len(site_locations),
                "total_successful": 0,
                "total_failed": len(site_locations),
                "failed_updates": failed_updates
            }
        
        # Extract kitsa_ids for bulk operations
        kitsa_ids = [site.kitsa_id for site in sites]
        
        # Build mapping of site_id -> location data
        site_id_to_location = {loc["site_id"]: loc for loc in site_locations}
        
        # ALL OPERATIONS BELOW ARE ATOMIC - if any fail, the entire transaction rolls back
        
        # 2. Bulk update SiteCurationMaster to UPDATED
        update_master_stmt = (
            update(SiteCurationMaster)
            .where(SiteCurationMaster.kitsa_id.in_(kitsa_ids))
            .values(action_type=CurationStatus.UPDATED)
        )
        master_result = await db.execute(update_master_stmt)
        logger.info(f"Updated {master_result.rowcount} SiteCurationMaster records to UPDATED status")
        
        # 3. Bulk set existing SiteCurationLocation records to is_current = False
        update_location_history_stmt = (
            update(SiteCurationLocation)
            .where(
                and_(
                    SiteCurationLocation.kitsa_id.in_(kitsa_ids),
                    SiteCurationLocation.is_current == True
                )
            )
            .values(is_current=False)
        )
        location_history_result = await db.execute(update_location_history_stmt)
        logger.info(f"Updated {location_history_result.rowcount} SiteCurationLocation records to is_current=False")
        
        # 4. Bulk add new SiteCurationLocation records
        new_location_records = []
        for site in sites:
            location_data = site_id_to_location[site.id]
            new_location_record = SiteCurationLocation(
                kitsa_id=site.kitsa_id,
                address=location_data.get("address"),
                address2=location_data.get("address2"),
                city=location_data.get("city"),
                state=location_data.get("state"),
                zip=location_data.get("zip"),
                country=location_data.get("country"),
                is_current=True,
                change_reason=reason,
                status=CurationVerificationStatus.APPROVED,
                created_at=current_time,
                updated_at=current_time
            )
            new_location_records.append(new_location_record)
        
        db.add_all(new_location_records)
        logger.info(f"Created {len(new_location_records)} new SiteCurationLocation records")
        
        # 5. Bulk update KitsaSiteNameLocation records using CASE statements
        # Build CASE statements for each field that may be updated
        from sqlalchemy import case
        
        # Batch the updates to avoid PostgreSQL parameter limit
        # Safe batch size: 5,000 sites per batch (allows for multiple CASE conditions per site)
        BATCH_SIZE = 5000
        total_locations_updated = 0
        all_site_ids_list = list(found_site_ids)
        
        for i in range(0, len(all_site_ids_list), BATCH_SIZE):
            batch_site_ids = all_site_ids_list[i:i + BATCH_SIZE]
            
            # Build CASE conditions for each field
            city_cases = []
            state_cases = []
            address_cases = []
            address2_cases = []
            zip_cases = []
            country_cases = []
            
            for site_id in batch_site_ids:
                location_data = site_id_to_location[site_id]
                
                # Only add to CASE if the field exists in the update data
                if "city" in location_data:
                    city_cases.append((KitsaSiteNameLocation.site_id == site_id, location_data.get("city")))
                if "state" in location_data:
                    state_cases.append((KitsaSiteNameLocation.site_id == site_id, location_data.get("state")))
                if "address" in location_data:
                    address_cases.append((KitsaSiteNameLocation.site_id == site_id, location_data.get("address")))
                if "address2" in location_data:
                    address2_cases.append((KitsaSiteNameLocation.site_id == site_id, location_data.get("address2")))
                if "zip" in location_data:
                    zip_cases.append((KitsaSiteNameLocation.site_id == site_id, location_data.get("zip")))
                if "country" in location_data:
                    country_cases.append((KitsaSiteNameLocation.site_id == site_id, location_data.get("country")))
            
            # Build update values dictionary with only fields that have CASE statements
            update_values = {"updated_at": current_time}
            
            if city_cases:
                update_values["city"] = case(*city_cases, else_=KitsaSiteNameLocation.city)
            if state_cases:
                update_values["state"] = case(*state_cases, else_=KitsaSiteNameLocation.state)
            if address_cases:
                update_values["address"] = case(*address_cases, else_=KitsaSiteNameLocation.address)
            if address2_cases:
                update_values["address2"] = case(*address2_cases, else_=KitsaSiteNameLocation.address2)
            if zip_cases:
                update_values["zip"] = case(*zip_cases, else_=KitsaSiteNameLocation.zip)
            if country_cases:
                update_values["country"] = case(*country_cases, else_=KitsaSiteNameLocation.country)
            
            # Execute bulk update with CASE for this batch
            update_locations_stmt = (
                update(KitsaSiteNameLocation)
                .where(KitsaSiteNameLocation.site_id.in_(batch_site_ids))
                .values(**update_values)
            )
            batch_result = await db.execute(update_locations_stmt)
            total_locations_updated += batch_result.rowcount
            logger.info(f"Batch {i//BATCH_SIZE + 1}: Updated {batch_result.rowcount} locations")
        
        logger.info(f"Updated {total_locations_updated} KitsaSiteNameLocation records total")
        
        # Verify all locations were updated
        if total_locations_updated != len(sites):
            error_msg = f"Expected to update {len(sites)} sites but only updated {total_locations_updated}"
            logger.error(error_msg)
            raise Exception(error_msg)
        
        # Flush to ensure all operations are executed before verification
        await db.flush()
        
        # === CRITICAL VERIFICATION: Ensure consistency before commit ===
        
        # 1. Verify all SiteCurationMaster records are marked as UPDATED
        verify_master_query = (
            select(func.count(SiteCurationMaster.id))
            .where(
                and_(
                    SiteCurationMaster.kitsa_id.in_(kitsa_ids),
                    SiteCurationMaster.action_type != CurationStatus.UPDATED
                )
            )
        )
        master_not_updated_result = await db.execute(verify_master_query)
        master_not_updated_count = master_not_updated_result.scalar()
        
        if master_not_updated_count > 0:
            error_msg = f"VERIFICATION FAILED: {master_not_updated_count} SiteCurationMaster records are not marked as UPDATED"
            logger.error(error_msg)
            raise Exception(error_msg)
        
        logger.info(f"Verified: All {len(kitsa_ids)} SiteCurationMaster records are marked as UPDATED")
        
        # 2. Verify all new SiteCurationLocation records are created with is_current=True
        verify_location_query = (
            select(func.count(SiteCurationLocation.id))
            .where(
                and_(
                    SiteCurationLocation.kitsa_id.in_(kitsa_ids),
                    SiteCurationLocation.is_current == True,
                    SiteCurationLocation.status == CurationVerificationStatus.APPROVED
                )
            )
        )
        location_count_result = await db.execute(verify_location_query)
        location_count = location_count_result.scalar()
        
        if location_count != len(kitsa_ids):
            error_msg = f"VERIFICATION FAILED: Expected {len(kitsa_ids)} location records, found {location_count}"
            logger.error(error_msg)
            raise Exception(error_msg)
        
        logger.info(f"Verified: All {location_count} SiteCurationLocation records created with is_current=True")
        
        # All verifications passed - safe to commit
        logger.info("All verifications passed - batch is consistent and ready for commit")
        
        # Build successful updates list
        successful_updates = [
            {
                "site_id": site.id,
                "kitsa_id": site.kitsa_id,
                "profile_id": site.profile_id,
                "new_location": site_id_to_location[site.id]
            }
            for site in sites
        ]
        
        logger.info(f"Bulk updated locations for {total_locations_updated} sites successfully by user {updated_by}")
        
        return {
            "success": True,
            "message": f"Bulk updated {len(successful_updates)} site locations successfully",
            "successful_updates": successful_updates,
            "failed_updates": [],
            "total_requested": len(site_locations),
            "total_successful": len(successful_updates),
            "total_failed": 0,
            "sites_updated": total_locations_updated
        }
        
    except Exception as e:
        logger.error(f"Error in bulk_update_site_locations_without_approval: {str(e)}")
        logger.error(f"Transaction will be rolled back - no sites updated")
        return {
            "success": False,
            "error": f"Database error: {str(e)}",
            "total_requested": len(site_locations) if site_locations else 0,
            "total_successful": 0,
            "total_failed": len(site_locations) if site_locations else 0
        }


async def bulk_rename_sites_without_approval(
    db: Session, 
    site_renames: List[Dict[str, Union[int, str]]], 
    reason: str, 
    renamed_by: int
) -> Dict[str, Any]:
    """
    Bulk rename multiple sites immediately without approval workflow (optimized for performance)
    Uses bulk SQL operations instead of processing sites one-by-one
    
    TRANSACTION SAFETY: All-or-nothing approach - if ANY operation fails, the entire batch is rolled back.
    This ensures database consistency and prevents partial updates.
    
    Args:
        db: Database session
        site_renames: List of dictionaries with site_id and new_name keys
        reason: Reason for rename
        renamed_by: User ID performing the rename
        
    Returns:
        dict: Result dictionary with success status and details
    """
    try:
        if not site_renames:
            return {
                "success": False,
                "error": "No site renames provided"
            }
        
        current_time = datetime.now(timezone.utc)
        
        # Extract all site_ids
        site_ids = [rename["site_id"] for rename in site_renames]
        
        # 1. Get all sites in one query
        sites_query = select(KitsaSite).where(KitsaSite.id.in_(site_ids))
        sites_result = await db.execute(sites_query)
        sites = sites_result.scalars().all()
        
        # Map site_id to site object for tracking
        sites_by_id = {site.id: site for site in sites}
        found_site_ids = set(sites_by_id.keys())
        missing_site_ids = set(site_ids) - found_site_ids
        
        # Build failed updates list for missing sites
        failed_renames = [
            {
                "site_id": site_id,
                "error": f"Site with ID {site_id} not found"
            }
            for site_id in missing_site_ids
        ]
        
        if not sites:
            return {
                "success": False,
                "error": f"None of the provided sites found",
                "total_requested": len(site_renames),
                "total_successful": 0,
                "total_failed": len(site_renames),
                "failed_renames": failed_renames
            }
        
        # If some sites are missing, fail the entire operation (all-or-nothing)
        if missing_site_ids:
            logger.error(f"Cannot rename batch: {len(missing_site_ids)} sites not found: {sorted(missing_site_ids)}")
            return {
                "success": False,
                "error": f"{len(missing_site_ids)} sites not found: {sorted(list(missing_site_ids)[:5])}{'...' if len(missing_site_ids) > 5 else ''}",
                "total_requested": len(site_renames),
                "total_successful": 0,
                "total_failed": len(site_renames),
                "failed_renames": failed_renames
            }
        
        # Extract kitsa_ids for bulk operations
        kitsa_ids = [site.kitsa_id for site in sites]
        
        # Build mapping of site_id -> new_name
        site_id_to_new_name = {rename["site_id"]: rename["new_name"] for rename in site_renames}
        
        # ALL OPERATIONS BELOW ARE ATOMIC - if any fail, the entire transaction rolls back
        
        # 2. Bulk update SiteCurationMaster to UPDATED
        update_master_stmt = (
            update(SiteCurationMaster)
            .where(SiteCurationMaster.kitsa_id.in_(kitsa_ids))
            .values(action_type=CurationStatus.UPDATED)
        )
        master_result = await db.execute(update_master_stmt)
        logger.info(f"Updated {master_result.rowcount} SiteCurationMaster records to UPDATED status")
        
        # 3. Bulk set existing SiteCurationName records to is_current = False
        update_name_history_stmt = (
            update(SiteCurationName)
            .where(
                and_(
                    SiteCurationName.kitsa_id.in_(kitsa_ids),
                    SiteCurationName.is_current == True
                )
            )
            .values(is_current=False)
        )
        name_history_result = await db.execute(update_name_history_stmt)
        logger.info(f"Updated {name_history_result.rowcount} SiteCurationName records to is_current=False")
        
        # 4. Bulk add new SiteCurationName records
        new_name_records = []
        for site in sites:
            new_name = site_id_to_new_name[site.id]
            new_name_record = SiteCurationName(
                kitsa_id=site.kitsa_id,
                name=new_name,
                is_current=True,
                change_reason=reason,
                status=CurationVerificationStatus.APPROVED,
                created_at=current_time,
                updated_at=current_time
            )
            new_name_records.append(new_name_record)
        
        db.add_all(new_name_records)
        logger.info(f"Created {len(new_name_records)} new SiteCurationName records")
        
        # 5. Bulk update KitsaSiteNameLocation records using CASE statements
        from sqlalchemy import case
        
        # Batch the updates to avoid PostgreSQL parameter limit
        # Safe batch size: 5,000 sites per batch
        BATCH_SIZE = 5000
        total_names_updated = 0
        all_site_ids_list = list(found_site_ids)
        
        for i in range(0, len(all_site_ids_list), BATCH_SIZE):
            batch_site_ids = all_site_ids_list[i:i + BATCH_SIZE]
            
            # Build CASE conditions for name updates
            name_cases = [
                (KitsaSiteNameLocation.site_id == site_id, site_id_to_new_name[site_id])
                for site_id in batch_site_ids
            ]
            
            # Build update values dictionary
            update_values = {
                "name": case(*name_cases, else_=KitsaSiteNameLocation.name),
                "updated_at": current_time
            }
            
            # Execute bulk update with CASE for this batch
            update_names_stmt = (
                update(KitsaSiteNameLocation)
                .where(KitsaSiteNameLocation.site_id.in_(batch_site_ids))
                .values(**update_values)
            )
            batch_result = await db.execute(update_names_stmt)
            total_names_updated += batch_result.rowcount
            logger.info(f"Batch {i//BATCH_SIZE + 1}: Updated {batch_result.rowcount} names")
        
        logger.info(f"Updated {total_names_updated} KitsaSiteNameLocation records total")
        
        # Verify all names were updated
        if total_names_updated != len(sites):
            error_msg = f"Expected to update {len(sites)} sites but only updated {total_names_updated}"
            logger.error(error_msg)
            raise Exception(error_msg)
        
        # Flush to ensure all operations are executed before verification
        await db.flush()
        
        # === CRITICAL VERIFICATION: Ensure consistency before commit ===
        
        # 1. Verify all SiteCurationMaster records are marked as UPDATED
        verify_master_query = (
            select(func.count(SiteCurationMaster.id))
            .where(
                and_(
                    SiteCurationMaster.kitsa_id.in_(kitsa_ids),
                    SiteCurationMaster.action_type != CurationStatus.UPDATED
                )
            )
        )
        master_not_updated_result = await db.execute(verify_master_query)
        master_not_updated_count = master_not_updated_result.scalar()
        
        if master_not_updated_count > 0:
            error_msg = f"VERIFICATION FAILED: {master_not_updated_count} SiteCurationMaster records are not marked as UPDATED"
            logger.error(error_msg)
            raise Exception(error_msg)
        
        logger.info(f"Verified: All {len(kitsa_ids)} SiteCurationMaster records are marked as UPDATED")
        
        # 2. Verify all new SiteCurationName records are created with is_current=True
        verify_name_query = (
            select(func.count(SiteCurationName.id))
            .where(
                and_(
                    SiteCurationName.kitsa_id.in_(kitsa_ids),
                    SiteCurationName.is_current == True,
                    SiteCurationName.status == CurationVerificationStatus.APPROVED
                )
            )
        )
        name_count_result = await db.execute(verify_name_query)
        name_count = name_count_result.scalar()
        
        if name_count != len(kitsa_ids):
            error_msg = f"VERIFICATION FAILED: Expected {len(kitsa_ids)} name records, found {name_count}"
            logger.error(error_msg)
            raise Exception(error_msg)
        
        logger.info(f"Verified: All {name_count} SiteCurationName records created with is_current=True")
        
        # All verifications passed - safe to commit
        logger.info("All verifications passed - batch is consistent and ready for commit")
        
        # Build successful renames list
        successful_renames = [
            {
                "site_id": site.id,
                "kitsa_id": site.kitsa_id,
                "profile_id": site.profile_id,
                "new_name": site_id_to_new_name[site.id]
            }
            for site in sites
        ]
        
        return {
            "success": True,
            "message": f"Renamed {len(successful_renames)} sites successfully",
            "successful_renames": successful_renames,
            "failed_renames": [],
            "total_requested": len(site_renames),
            "total_successful": len(successful_renames),
            "total_failed": 0
        }
        
    except Exception as e:
        logger.error(f"Error in bulk_rename_sites_without_approval: {str(e)}")
        raise  # Re-raise to trigger rollback


async def rename_sites_without_approval(db: Session, site_renames: List[Dict[str, Union[int, str]]], reason: str, renamed_by: int) -> Dict[str, Any]:
    """
    Rename multiple sites immediately without approval workflow (for admin/legacy use)
    
    DEPRECATED: Use bulk_rename_sites_without_approval for better performance.
    This function processes sites one-by-one and is kept for backward compatibility only.
    
    Args:
        db: Database session
        site_renames: List of dictionaries with site_id and new_name keys
        reason: Reason for rename
        renamed_by: User ID performing the rename
        
    Returns:
        dict: Result dictionary with success status and details
    """
    try:
        successful_renames = []
        failed_renames = []
        
        for site_rename_item in site_renames:
            try:
                site_id = site_rename_item.get("site_id")
                new_name = site_rename_item.get("new_name")
                
                if not site_id or not new_name:
                    failed_renames.append({
                        "site_id": site_id,
                        "new_name": new_name,
                        "error": "Missing site_id or new_name"
                    })
                    continue
                
                # Find the site and get its kitsa_id
                site_query = select(KitsaSite).where(KitsaSite.id == site_id)
                site_result = await db.execute(site_query)
                site = site_result.scalar_one_or_none()
                
                if not site:
                    failed_renames.append({
                        "site_id": site_id,
                        "new_name": new_name,
                        "error": f"Site with ID {site_id} not found"
                    })
                    continue
                
                kitsa_id = site.kitsa_id
                profile_id = site.profile_id
                
                # Get current name for logging
                current_name_query = select(KitsaSiteNameLocation.name).where(
                    KitsaSiteNameLocation.site_id == site_id
                )
                current_name_result = await db.execute(current_name_query)
                current_name = current_name_result.scalar_one_or_none()
                
                # Update SiteCurationMaster action_type to UPDATED
                update_master_stmt = (
                    update(SiteCurationMaster)
                    .where(SiteCurationMaster.kitsa_id == kitsa_id)
                    .values(action_type=CurationStatus.UPDATED)
                )
                await db.execute(update_master_stmt)

                # Set existing SiteCurationName records to is_current = False
                update_name_stmt = (
                    update(SiteCurationName)
                    .where(
                        and_(
                            SiteCurationName.kitsa_id == kitsa_id,
                            SiteCurationName.is_current == True
                        )
                    )
                    .values(is_current=False)
                )
                await db.execute(update_name_stmt)
                
                # Add new SiteCurationName record
                new_name_record = SiteCurationName(
                    kitsa_id=kitsa_id,
                    name=new_name,
                    is_current=True,
                    change_reason=reason,
                    status=CurationVerificationStatus.APPROVED
                )
                db.add(new_name_record)
                
                # Update the site name in KitsaSiteNameLocation
                update_location_stmt = (
                    update(KitsaSiteNameLocation)
                    .where(KitsaSiteNameLocation.site_id == site_id)
                    .values(name=new_name)
                )
                await db.execute(update_location_stmt)
                
                successful_renames.append({
                    "site_id": site_id,
                    "kitsa_id": kitsa_id,
                    "profile_id": profile_id,
                    "old_name": current_name,
                    "new_name": new_name
                })
                
                logger.info(f"Successfully renamed site {site_id} (kitsa_id: {kitsa_id}) from '{current_name}' to '{new_name}' by user {renamed_by}")
                
            except Exception as e:
                failed_renames.append({
                    "site_id": site_rename_item.get("site_id"),
                    "new_name": site_rename_item.get("new_name"),
                    "error": f"Error processing site {site_rename_item.get('site_id')}: {str(e)}"
                })
                logger.error(f"Error renaming site {site_rename_item.get('site_id')}: {str(e)}")
        
        return {
            "success": len(successful_renames) > 0,
            "message": f"Renamed {len(successful_renames)} sites, {len(failed_renames)} failed",
            "successful_renames": successful_renames,
            "failed_renames": failed_renames,
            "total_requested": len(site_renames),
            "total_successful": len(successful_renames),
            "total_failed": len(failed_renames)
        }
        
    except Exception as e:
        logger.error(f"Error in rename_sites_without_approval: {str(e)}")
        return {
            "success": False,
            "error": f"Database error: {str(e)}"
        }


async def update_site_locations_without_approval(
    db: Session, 
    site_locations: List[Dict[str, Union[int, str, None]]], 
    reason: str = "Location updated", 
    updated_by: int = None
) -> Dict[str, Any]:
    """
    Update location for multiple sites immediately without approval workflow (for admin/legacy use)
    Will also update coordinates if latitude/longitude are provided in the site_locations data
    
    Args:
        db: Database session
        site_locations: List of dictionaries with site_id and location data (may include lat/lng)
        reason: Reason for location update
        updated_by: User ID performing the update
        
    Returns:
        dict: Result dictionary with success status and details
    """
    try:
        successful_updates = []
        failed_updates = []
        
        for site_location_item in site_locations:
            try:
                site_id = site_location_item.get("site_id")
                
                if not site_id:
                    failed_updates.append({
                        "site_id": site_id,
                        "location_data": site_location_item,
                        "error": "Missing site_id"
                    })
                    continue
                
                # Find the site and get its kitsa_id
                site_query = select(KitsaSite).where(KitsaSite.id == site_id)
                site_result = await db.execute(site_query)
                site = site_result.scalar_one_or_none()
                
                if not site:
                    failed_updates.append({
                        "site_id": site_id,
                        "location_data": site_location_item,
                        "error": f"Site with ID {site_id} not found"
                    })
                    continue
                
                kitsa_id = site.kitsa_id
                profile_id = site.profile_id
                
                # Get current location for logging
                current_location_query = select(KitsaSiteNameLocation).where(
                    KitsaSiteNameLocation.site_id == site_id
                )
                current_location_result = await db.execute(current_location_query)
                current_location = current_location_result.scalar_one_or_none()
                
                old_location = {}
                old_coordinates = {}
                if current_location:
                    old_location = {
                        "address": current_location.address,
                        "address2": current_location.address2,
                        "city": current_location.city,
                        "state": current_location.state,
                        "zip": current_location.zip,
                        "country": current_location.country
                    }
                    old_coordinates = {
                        "latitude": float(current_location.latitude) if current_location.latitude else None,
                        "longitude": float(current_location.longitude) if current_location.longitude else None
                    }

                # Extract location fields (including None values)
                address = site_location_item.get("address")
                address2 = site_location_item.get("address2")
                city = site_location_item.get("city")
                state = site_location_item.get("state")
                zip = site_location_item.get("zip")
                country = site_location_item.get("country")
                
                # Extract coordinate fields if updating coordinates
                latitude = site_location_item.get("latitude")
                longitude = site_location_item.get("longitude")
                coordinate_source = site_location_item.get("coordinate_source", "manual")

                # Update SiteCurationMaster action_type to UPDATED
                update_master_stmt = (
                    update(SiteCurationMaster)
                    .where(SiteCurationMaster.kitsa_id == kitsa_id)
                    .values(action_type=CurationStatus.UPDATED)
                )
                await db.execute(update_master_stmt)
                
                # Set existing SiteCurationLocation records to is_current = False
                update_location_stmt = (
                    update(SiteCurationLocation)
                    .where(
                        and_(
                            SiteCurationLocation.kitsa_id == kitsa_id,
                            SiteCurationLocation.is_current == True
                        )
                    )
                    .values(is_current=False)
                )
                await db.execute(update_location_stmt)
                
                # Add new SiteCurationLocation record (with all fields, including None)
                new_location_record = SiteCurationLocation(
                    kitsa_id=kitsa_id,
                    address=address,
                    address2=address2,
                    city=city,
                    state=state,
                    zip=zip,
                    country=country,
                    is_current=True,
                    change_reason=reason,
                    status=CurationVerificationStatus.APPROVED
                )
                db.add(new_location_record)
                
                # Handle coordinates if provided
                coordinates_data = None
                if latitude is not None and longitude is not None:
                    # Set existing SiteCurationCoordinates records to is_current = False
                    update_coordinates_stmt = (
                        update(SiteCurationCoordinates)
                        .where(
                            and_(
                                SiteCurationCoordinates.kitsa_id == kitsa_id,
                                SiteCurationCoordinates.is_current == True
                            )
                        )
                        .values(is_current=False)
                    )
                    await db.execute(update_coordinates_stmt)
                    
                    # Add new SiteCurationCoordinates record
                    new_coordinates_record = SiteCurationCoordinates(
                        kitsa_id=kitsa_id,
                        latitude=Decimal(str(latitude)),
                        longitude=Decimal(str(longitude)),
                        coordinate_source=coordinate_source,
                        is_current=True,
                        change_reason=reason,
                        status=CurationVerificationStatus.APPROVED
                    )
                    db.add(new_coordinates_record)
                    
                    coordinates_data = {
                        "latitude": latitude,
                        "longitude": longitude,
                        "coordinate_source": coordinate_source
                    }
                
                # Update the site location in KitsaSiteNameLocation
                update_values = {
                    "address": address,
                    "address2": address2,
                    "city": city,
                    "state": state,
                    "zip": zip,
                    "country": country
                }
                
                # Add coordinates to update if provided
                if latitude is not None and longitude is not None:
                    update_values["latitude"] = Decimal(str(latitude))
                    update_values["longitude"] = Decimal(str(longitude))
                
                update_site_location_stmt = (
                    update(KitsaSiteNameLocation)
                    .where(KitsaSiteNameLocation.site_id == site_id)
                    .values(**update_values)
                )
                await db.execute(update_site_location_stmt)
                
                update_data = {
                    "site_id": site_id,
                    "kitsa_id": kitsa_id,
                    "profile_id": profile_id,
                    "old_location": old_location,
                    "new_location": {
                        "address": address,
                        "address2": address2,
                        "city": city,
                        "state": state,
                        "zip": zip,
                        "country": country
                    }
                }
                
                if coordinates_data:
                    update_data["old_coordinates"] = old_coordinates
                    update_data["new_coordinates"] = coordinates_data
                
                successful_updates.append(update_data)
                
                logger.info(f"Successfully updated location{' and coordinates' if coordinates_data else ''} for site {site_id} (kitsa_id: {kitsa_id}) by user {updated_by}")
                
            except Exception as e:
                failed_updates.append({
                    "site_id": site_location_item.get("site_id"),
                    "location_data": site_location_item,
                    "error": f"Error processing site {site_location_item.get('site_id')}: {str(e)}"
                })
                logger.error(f"Error updating location for site {site_location_item.get('site_id')}: {str(e)}")
        
        message_parts = [f"Updated location for {len(successful_updates)} sites"]
        coords_count = len([u for u in successful_updates if "new_coordinates" in u])
        if coords_count > 0:
            message_parts.append(f"including coordinates for {coords_count} sites")
        if failed_updates:
            message_parts.append(f"{len(failed_updates)} failed")
        
        return {
            "success": len(successful_updates) > 0,
            "message": ", ".join(message_parts),
            "successful_updates": successful_updates,
            "failed_updates": failed_updates,
            "total_requested": len(site_locations),
            "total_successful": len(successful_updates),
            "total_failed": len(failed_updates)
        }
        
    except Exception as e:
        logger.error(f"Error in update_site_locations_without_approval: {str(e)}")
        return {
            "success": False,
            "error": f"Database error: {str(e)}"
        }


async def update_site_coordinates_without_approval(
    db: Session, 
    site_coordinates: List[Dict[str, Union[int, float, str]]], 
    reason: str = "Coordinates updated", 
    updated_by: int = None
) -> Dict[str, Any]:
    """
    Update coordinates for multiple sites immediately without approval workflow (for admin/legacy use)
    
    Args:
        db: Database session
        site_coordinates: List of dictionaries with site_id and coordinate data
        reason: Reason for coordinates update
        updated_by: User ID performing the update
        
    Returns:
        dict: Result dictionary with success status and details
    """
    try:
        successful_updates = []
        failed_updates = []
        
        for site_coordinates_item in site_coordinates:
            try:
                site_id = site_coordinates_item.get("site_id")
                latitude = site_coordinates_item.get("latitude")
                longitude = site_coordinates_item.get("longitude")
                coordinate_source = site_coordinates_item.get("coordinate_source", "manual")
                
                if not site_id or latitude is None or longitude is None:
                    failed_updates.append({
                        "site_id": site_id,
                        "coordinates": site_coordinates_item,
                        "error": "Missing site_id, latitude, or longitude"
                    })
                    continue
                
                # Find the site and get its kitsa_id
                site_query = select(KitsaSite).where(KitsaSite.id == site_id)
                site_result = await db.execute(site_query)
                site = site_result.scalar_one_or_none()
                
                if not site:
                    failed_updates.append({
                        "site_id": site_id,
                        "coordinates": site_coordinates_item,
                        "error": f"Site with ID {site_id} not found"
                    })
                    continue
                
                kitsa_id = site.kitsa_id
                profile_id = site.profile_id
                
                # Get current coordinates for logging
                current_coordinates_query = select(
                    KitsaSiteNameLocation.latitude,
                    KitsaSiteNameLocation.longitude
                ).where(KitsaSiteNameLocation.site_id == site_id)
                current_coordinates_result = await db.execute(current_coordinates_query)
                current_coordinates_row = current_coordinates_result.first()
                
                old_coordinates = {}
                if current_coordinates_row:
                    old_coordinates = {
                        "latitude": float(current_coordinates_row.latitude) if current_coordinates_row.latitude else None,
                        "longitude": float(current_coordinates_row.longitude) if current_coordinates_row.longitude else None
                    }

                # Update SiteCurationMaster action_type to UPDATED
                update_master_stmt = (
                    update(SiteCurationMaster)
                    .where(SiteCurationMaster.kitsa_id == kitsa_id)
                    .values(action_type=CurationStatus.UPDATED)
                )
                await db.execute(update_master_stmt)
                
                # Set existing SiteCurationCoordinates records to is_current = False
                update_coordinates_stmt = (
                    update(SiteCurationCoordinates)
                    .where(
                        and_(
                            SiteCurationCoordinates.kitsa_id == kitsa_id,
                            SiteCurationCoordinates.is_current == True
                        )
                    )
                    .values(is_current=False)
                )
                await db.execute(update_coordinates_stmt)
                
                # Add new SiteCurationCoordinates record
                new_coordinates_record = SiteCurationCoordinates(
                    kitsa_id=kitsa_id,
                    latitude=Decimal(str(latitude)),
                    longitude=Decimal(str(longitude)),
                    coordinate_source=coordinate_source,
                    is_current=True,
                    change_reason=reason,
                    status=CurationVerificationStatus.APPROVED
                )
                db.add(new_coordinates_record)
                
                # Update the site coordinates in KitsaSiteNameLocation
                update_site_coordinates_stmt = (
                    update(KitsaSiteNameLocation)
                    .where(KitsaSiteNameLocation.site_id == site_id)
                    .values(
                        latitude=Decimal(str(latitude)),
                        longitude=Decimal(str(longitude))
                    )
                )
                await db.execute(update_site_coordinates_stmt)
                
                successful_updates.append({
                    "site_id": site_id,
                    "kitsa_id": kitsa_id,
                    "profile_id": profile_id,
                    "old_coordinates": old_coordinates,
                    "new_coordinates": {
                        "latitude": latitude,
                        "longitude": longitude,
                        "coordinate_source": coordinate_source
                    }
                })
                
                logger.info(f"Successfully updated coordinates for site {site_id} (kitsa_id: {kitsa_id}) by user {updated_by}")
                
            except Exception as e:
                failed_updates.append({
                    "site_id": site_coordinates_item.get("site_id"),
                    "coordinates": site_coordinates_item,
                    "error": f"Error processing site {site_coordinates_item.get('site_id')}: {str(e)}"
                })
                logger.error(f"Error updating coordinates for site {site_coordinates_item.get('site_id')}: {str(e)}")
        
        return {
            "success": len(successful_updates) > 0,
            "message": f"Updated coordinates for {len(successful_updates)} sites, {len(failed_updates)} failed",
            "successful_updates": successful_updates,
            "failed_updates": failed_updates,
            "total_requested": len(site_coordinates),
            "total_successful": len(successful_updates),
            "total_failed": len(failed_updates)
        }
        
    except Exception as e:
        logger.error(f"Error in update_site_coordinates_without_approval: {str(e)}")
        return {
            "success": False,
            "error": f"Database error: {str(e)}"
        }


async def recalculate_site_statistics(db: Session, site_id: int) -> Dict[str, Any]:
    """
    Recalculate site statistics based on its associated CTGov trials
    Also updates the helper tables for conditions and sponsors for efficiency
    Matches the logic from handler_make_helper_tables.py
    """
    try:
        # Get site trial statuses and count data using SQLAlchemy ORM
        status_query = (
            select(
                KitsaCtGovSiteMapping.site_id,
                Facilities.nct_id,
                Facilities.status
            )
            .select_from(Facilities)
            .join(KitsaCtGovSiteMapping, Facilities.id == KitsaCtGovSiteMapping.ctgov_facility_id)
            .where(KitsaCtGovSiteMapping.site_id == site_id)
            .distinct()
        )
        
        status_result = await db.execute(status_query)
        
        # Process statuses and count trials
        # Build mapping of trials to their statuses across all facilities
        site_statuses = []
        site_nct_ids = set()
        trial_to_statuses = defaultdict(set)  # nct_id -> set of statuses
        
        for row in status_result:
            status = row.status.upper() if row.status else "UNKNOWN"
            nct_id = row.nct_id
            
            site_statuses.append(status)
            
            if nct_id:
                site_nct_ids.add(nct_id)
                # Track all statuses for each trial
                if row.status:
                    trial_to_statuses[nct_id].add(status)
        
        # PRIORITY-BASED FIX: Assign each trial to ONE status based on priority
        # This prevents double-counting when a trial has mixed statuses across facilities
        trial_to_primary_status = {}
        for nct_id, statuses in trial_to_statuses.items():
            # Get highest priority status for this trial
            primary_status = SiteStatusManager.get_highest_priority_status(list(statuses))
            if primary_status:
                trial_to_primary_status[nct_id] = primary_status
        
        # Now count trials by their primary status (no double-counting)
        status_to_trials = defaultdict(set)
        for nct_id, primary_status in trial_to_primary_status.items():
            status_to_trials[primary_status].add(nct_id)
        
        # Count unique trials per status
        status_counts = {status: len(trials) for status, trials in status_to_trials.items()}
        
        # Calculate trial counts
        total_trials_count = len(site_nct_ids)
        
        # Determine highest priority status
        if not site_statuses or all(s == "UNKNOWN" for s in site_statuses):
            site_status = "UNKNOWN"
        else:
            valid_statuses = [s for s in site_statuses if s != "UNKNOWN"]
            if valid_statuses:
                site_status = SiteStatusManager.get_highest_priority_status(valid_statuses) or "UNKNOWN"
            else:
                site_status = "UNKNOWN"
        
        # Calculate status-specific counts
        active_trials_count = sum(
            status_counts.get(status, 0) 
            for status in SiteStatusManager.ACTIVE_STATUSES
        )
        
        recruiting_trials_count = sum(
            status_counts.get(status, 0) 
            for status in SiteStatusManager.RECRUITING_STATUSES
        )
        
        completed_trials_count = status_counts.get("COMPLETED", 0)
        
        # Get trial dates using SQLAlchemy ORM
        dates_query = (
            select(
                func.min(Studies.start_date).label('first_trial_date'),
                func.max(Studies.completion_date).label('last_trial_date')
            )
            .select_from(Studies)
            .join(Facilities, Studies.nct_id == Facilities.nct_id)
            .join(KitsaCtGovSiteMapping, Facilities.id == KitsaCtGovSiteMapping.ctgov_facility_id)
            .where(KitsaCtGovSiteMapping.site_id == site_id)
        )
        
        dates_result = await db.execute(dates_query)
        dates_row = dates_result.first()
        
        first_trial_date = dates_row.first_trial_date if dates_row else None
        last_trial_date = dates_row.last_trial_date if dates_row else None
        
        # === CONSOLIDATE CONDITIONS WORK ===
        # Delete existing conditions and rebuild
        delete_conditions_stmt = delete(SiteConditions).where(SiteConditions.site_id == site_id)
        await db.execute(delete_conditions_stmt)
        
        # Get conditions with full details needed for both helper table and statistics
        conditions_query = (
            select(
                Conditions.name.label('condition_name'),
                func.lower(Conditions.name).label('normalized_name'),
                func.count(Conditions.nct_id).label('trial_count')
            )
            .select_from(KitsaCtGovSiteMapping)
            .join(Facilities, KitsaCtGovSiteMapping.ctgov_facility_id == Facilities.id)
            .join(Conditions, Facilities.nct_id == Conditions.nct_id)
            .where(KitsaCtGovSiteMapping.site_id == site_id)
            .group_by(Conditions.name, func.lower(Conditions.name))
        )
        
        conditions_result = await db.execute(conditions_query)
        conditions_data = conditions_result.fetchall()
        
        # Insert new conditions into helper table AND collect for statistics
        # Build list with trial counts for ranking
        conditions_list = []
        for condition_row in conditions_data:
            # Add to helper table
            new_condition = SiteConditions(
                site_id=site_id,
                condition_name=condition_row.condition_name,
                normalized_name=condition_row.normalized_name,
                trial_count=condition_row.trial_count
            )
            db.add(new_condition)
            
            # Collect for ranking
            conditions_list.append({
                "name": condition_row.condition_name,
                "trial_count": condition_row.trial_count
            })
        
        # Sort by trial count (descending) using shared utility
        all_conditions = rank_entities_by_trial_count(conditions_list, "name")
        
        # === CONSOLIDATE SPONSORS WORK ===
        # Delete existing sponsors and rebuild
        delete_sponsors_stmt = delete(SiteSponsors).where(SiteSponsors.site_id == site_id)
        await db.execute(delete_sponsors_stmt)
        
        # Get sponsors with full details needed for both helper table and statistics
        sponsors_query = (
            select(
                Sponsors.name.label('sponsor_name'),
                func.lower(Sponsors.name).label('normalized_name'),
                func.count(Sponsors.nct_id).label('trial_count')
            )
            .select_from(KitsaCtGovSiteMapping)
            .join(Facilities, KitsaCtGovSiteMapping.ctgov_facility_id == Facilities.id)
            .join(Sponsors, Facilities.nct_id == Sponsors.nct_id)
            .where(KitsaCtGovSiteMapping.site_id == site_id)
            .group_by(Sponsors.name, func.lower(Sponsors.name))
        )
        
        sponsors_result = await db.execute(sponsors_query)
        sponsors_data = sponsors_result.fetchall()
        
        # Insert new sponsors into helper table AND collect for statistics
        # Build list with trial counts for ranking
        sponsors_list = []
        for sponsor_row in sponsors_data:
            # Add to helper table
            new_sponsor = SiteSponsors(
                site_id=site_id,
                sponsor_name=sponsor_row.sponsor_name,
                normalized_name=sponsor_row.normalized_name,
                trial_count=sponsor_row.trial_count
            )
            db.add(new_sponsor)
            
            # Collect for ranking
            sponsors_list.append({
                "name": sponsor_row.sponsor_name,
                "trial_count": sponsor_row.trial_count
            })
        
        # Sort by trial count (descending) using shared utility
        all_sponsors = rank_entities_by_trial_count(sponsors_list, "name")
        
        # === SIMPLIFIED STATISTICS UPDATE ===
        # Use UPSERT instead of DELETE+INSERT for better atomicity and performance
        # This handles race conditions better and is more efficient
        current_time = datetime.now(timezone.utc)
        
        # Prepare statistics data
        stats_data = {
            "site_id": site_id,
            "active_trials_count": active_trials_count,
            "recruiting_trials_count": recruiting_trials_count,
            "completed_trials_count": completed_trials_count,
            "total_trials_count": total_trials_count,
            "unique_sponsors_count": len(all_sponsors),
            "all_sponsors": all_sponsors,
            "unique_conditions_count": len(all_conditions),
            "all_conditions": all_conditions,
            "recruitment_status_summary": {
                "is_active": SiteStatusManager.is_active_status(site_status),
                "status_counts": status_counts
            },
            "first_trial_date": first_trial_date,
            "last_trial_date": last_trial_date,
            "created_at": current_time,
            "updated_at": current_time
        }
        
        # UPSERT: Insert or update on conflict
        from sqlalchemy.dialects.postgresql import insert
        stmt = insert(SiteStatistics).values(**stats_data).on_conflict_do_update(
            index_elements=['site_id'],
            set_={k: v for k, v in stats_data.items() if k != 'site_id'}
        )
        await db.execute(stmt)
        
        logger.info(f"Recalculated {len(all_conditions)} conditions, {len(all_sponsors)} sponsors, and statistics for site {site_id}")
        
        return {
            "success": True,
            "statistics": {
                "active_trials_count": active_trials_count,
                "recruiting_trials_count": recruiting_trials_count,
                "completed_trials_count": completed_trials_count,
                "total_trials_count": total_trials_count,
                "unique_sponsors_count": len(all_sponsors),
                "unique_conditions_count": len(all_conditions),
                "site_status": site_status
            },
            "conditions_count": len(all_conditions),
            "sponsors_count": len(all_sponsors)
        }
        
    except Exception as e:
        logger.error(f"Error recalculating statistics for site {site_id}: {str(e)}")
        return {
            "success": False,
            "error": f"Error recalculating statistics: {str(e)}"
        }


async def bulk_merge_sites_without_approval(
    db_m: Session,
    db_t: Session,
    merge_groups: List[Dict[str, Any]],
    reason: str,
    merged_by: int,
    skip_merge_records: bool = False
) -> Dict[str, Any]:
    """
    Bulk merge multiple groups of sites in a single transaction (massive performance optimization)
    Each group has one parent and multiple children
    All operations (transfers, deletions, status updates) are executed in bulk across ALL groups
    
    This is MUCH faster than calling merge_sites_without_approval in a loop because:
    - Single transaction for all groups (not one per group)
    - Bulk SQL operations (IN clauses with ALL site IDs at once)
    - Single verification pass at the end
    - Deferred statistics recalculation (handled separately after all merges)
    
    Args:
        db_m: Database session (website/curation DB)
        db_t: Portal database session (used for MySiteSelectionSites queries)
        merge_groups: List of merge group dictionaries, each with:
            - parent_site_id: Parent site ID
            - child_site_ids: List of child site IDs to merge into parent
            - group_id: Optional group identifier for tracking
        reason: Reason for merge
        merged_by: User ID performing the merge
        skip_merge_records: If True, skip creating new SiteCurationMerge records
        
    Returns:
        dict: Result dictionary with success status and details
        
    Example:
        >>> merge_groups = [
        ...     {"parent_site_id": 100, "child_site_ids": [101, 102, 103]},
        ...     {"parent_site_id": 200, "child_site_ids": [201, 202]},
        ...     {"parent_site_id": 300, "child_site_ids": [301, 302, 303, 304]},
        ... ]
        >>> result = await bulk_merge_sites_without_approval(db, merge_groups, "Bulk merge", 1)
    """
    try:
        if not merge_groups:
            return {
                "success": False,
                "error": "No merge groups provided"
            }
        
        # Extract all parent and child site IDs across ALL groups
        all_parent_site_ids = []
        all_child_site_ids = []
        parent_to_children = {}  # parent_site_id -> [child_site_ids]
        
        for group in merge_groups:
            parent_id = group.get("parent_site_id")
            child_ids = group.get("child_site_ids", [])
            
            if not parent_id or not child_ids:
                logger.warning(f"Skipping invalid group: {group}")
                continue
            
            all_parent_site_ids.append(parent_id)
            all_child_site_ids.extend(child_ids)
            parent_to_children[parent_id] = child_ids
        
        # Validate no overlap between parents and children
        parent_set = set(all_parent_site_ids)
        child_set = set(all_child_site_ids)
        overlap = parent_set & child_set
        
        if overlap:
            return {
                "success": False,
                "error": f"Site IDs cannot be both parent and child: {sorted(overlap)}"
            }
        
        # Get all sites (parents + children) in a single query
        all_site_ids = list(parent_set | child_set)
        all_sites_query = select(KitsaSite).where(KitsaSite.id.in_(all_site_ids))
        all_sites_result = await db_m.execute(all_sites_query)
        all_sites = all_sites_result.scalars().all()
        
        # Map site_id -> site object
        sites_by_id = {site.id: site for site in all_sites}
        
        # Validate all parents exist
        missing_parents = parent_set - set(sites_by_id.keys())
        if missing_parents:
            return {
                "success": False,
                "error": f"Parent sites not found: {sorted(missing_parents)}"
            }
        
        # Validate all children exist
        missing_children = child_set - set(sites_by_id.keys())
        if missing_children:
            return {
                "success": False,
                "error": f"Child sites not found: {sorted(missing_children)}"
            }
        
        # Extract all child kitsa_ids for bulk operations
        all_child_kitsa_ids = [sites_by_id[child_id].kitsa_id for child_id in all_child_site_ids]
        
        # Map parent_site_id -> parent_kitsa_id for merge records
        parent_id_to_kitsa_id = {
            parent_id: sites_by_id[parent_id].kitsa_id
            for parent_id in all_parent_site_ids
        }
        
        current_time = datetime.now(timezone.utc)
        
        # === BULK OPERATIONS ACROSS ALL GROUPS ===
        
        # 0. Update MySiteSelectionSites references BEFORE merging to prevent data loss
        # This ensures users don't lose their site selections when child sites are deleted
        # Use bulk SQL operations to avoid ORM tracking issues with cascade deletions
        site_selection_updates = 0
        site_selection_deletes = 0
        
        for parent_id, child_ids in parent_to_children.items():
            # Find all MySiteSelectionSites records that reference child sites
            # Using raw query to get IDs only, avoiding ORM object tracking
            child_selection_query = select(
                MySiteSelectionSites.id,
                MySiteSelectionSites.trial_id,
                MySiteSelectionSites.module_id,
                MySiteSelectionSites.tags,
                MySiteSelectionSites.notes
            ).where(
                MySiteSelectionSites.site_id.in_(child_ids)
            )
            child_selection_result = await db_t.execute(child_selection_query)
            child_site_selection_records = child_selection_result.all()
            
            if not child_site_selection_records:
                continue
            
            # Process each child selection record
            records_to_delete = []
            records_to_update = []
            
            for record_id, trial_id, module_id, tags, notes in child_site_selection_records:
                # Check if parent site already exists for this (trial_id, module_id)
                check_query = select(
                    MySiteSelectionSites.id,
                    MySiteSelectionSites.tags,
                    MySiteSelectionSites.notes
                ).where(
                    MySiteSelectionSites.trial_id == trial_id,
                    MySiteSelectionSites.module_id == module_id,
                    MySiteSelectionSites.site_id == parent_id
                )
                check_result = await db_t.execute(check_query)
                existing_parent = check_result.first()
                
                if existing_parent:
                    # Parent already exists - merge tags/notes into parent, then delete child
                    existing_parent_id, existing_tags, existing_notes = existing_parent
                    
                    # Build merged tags
                    merged_tags = None
                    if tags or existing_tags:
                        existing_tags_set = set(existing_tags or [])
                        new_tags_set = set(tags or [])
                        merged_tags = list(existing_tags_set | new_tags_set)
                    
                    # Build merged notes
                    merged_notes = None
                    if notes:
                        if existing_notes:
                            merged_notes = existing_notes + f"\n---\n{notes}"
                        else:
                            merged_notes = notes
                    elif existing_notes:
                        merged_notes = existing_notes
                    
                    # Update parent with merged data
                    update_values = {}
                    if merged_tags is not None:
                        update_values['tags'] = merged_tags
                    if merged_notes is not None:
                        update_values['notes'] = merged_notes
                    
                    if update_values:
                        update_parent_stmt = (
                            update(MySiteSelectionSites)
                            .where(MySiteSelectionSites.id == existing_parent_id)
                            .values(**update_values)
                        )
                        await db_t.execute(update_parent_stmt)
                    
                    # Mark child for deletion
                    records_to_delete.append(record_id)
                else:
                    # No parent record - mark child for update to point to parent
                    records_to_update.append(record_id)
            
            # Execute bulk delete for duplicate child records
            if records_to_delete:
                delete_stmt = delete(MySiteSelectionSites).where(
                    MySiteSelectionSites.id.in_(records_to_delete)
                )
                delete_result = await db_t.execute(delete_stmt)
                site_selection_deletes += delete_result.rowcount
            
            # Execute bulk update for child records to point to parent
            if records_to_update:
                update_stmt = (
                    update(MySiteSelectionSites)
                    .where(MySiteSelectionSites.id.in_(records_to_update))
                    .values(site_id=parent_id)
                )
                update_result = await db_t.execute(update_stmt)
                site_selection_updates += update_result.rowcount
        
        if site_selection_updates > 0 or site_selection_deletes > 0:
            logger.info(
                f"Updated MySiteSelectionSites: {site_selection_updates} records updated, "
                f"{site_selection_deletes} duplicates deleted"
            )
            # Flush to ensure MySiteSelectionSites changes are committed before proceeding
            await db_t.flush()
        
        # 1. Handle chain merging - check if any children were previously parents
        existing_children_query = select(SiteCurationMerge).where(
            and_(
                SiteCurationMerge.target_kitsa_id.in_(all_child_kitsa_ids),
                SiteCurationMerge.status == CurationVerificationStatus.APPROVED
            )
        )
        existing_children_result = await db_m.execute(existing_children_query)
        existing_children = existing_children_result.scalars().all()
        
        # Build mapping of old parent kitsa_id -> new parent kitsa_id
        # For chain merging: if child A was previously parent of B, redirect B to new parent
        child_kitsa_to_new_parent = {}
        for parent_id, child_ids in parent_to_children.items():
            parent_kitsa_id = parent_id_to_kitsa_id[parent_id]
            for child_id in child_ids:
                child_kitsa_id = sites_by_id[child_id].kitsa_id
                child_kitsa_to_new_parent[child_kitsa_id] = parent_kitsa_id
        
        # Update all previous children to point to their new parents in bulk
        redirected_children = 0
        if existing_children:
            # Update each chain to point to the correct new parent
            for child_record in existing_children:
                old_parent_kitsa = child_record.target_kitsa_id
                if old_parent_kitsa in child_kitsa_to_new_parent:
                    # This old parent is now a child, redirect to its new parent
                    new_parent_kitsa = child_kitsa_to_new_parent[old_parent_kitsa]
                    child_record.target_kitsa_id = new_parent_kitsa
                    redirected_children += 1
            
            logger.info(f"Redirected {redirected_children} merge chain records")
        
        # 2. Set existing SiteCurationMerge records for ALL children to is_current = False
        if all_child_kitsa_ids:
            update_merge_stmt = (
                update(SiteCurationMerge)
                .where(
                    and_(
                        SiteCurationMerge.kitsa_id.in_(all_child_kitsa_ids),
                        SiteCurationMerge.is_current == True
                    )
                )
                .values(is_current=False)
            )
            await db_m.execute(update_merge_stmt)
        
        # 3. Add new SiteCurationMerge records for all children with APPROVED status
        if not skip_merge_records and all_child_kitsa_ids:
            merge_records = []
            for parent_id, child_ids in parent_to_children.items():
                parent_kitsa_id = parent_id_to_kitsa_id[parent_id]
                for child_id in child_ids:
                    child_kitsa_id = sites_by_id[child_id].kitsa_id
                    new_merge_record = SiteCurationMerge(
                        kitsa_id=child_kitsa_id,
                        target_kitsa_id=parent_kitsa_id,
                        is_current=True,
                        change_reason=reason,
                        status=CurationVerificationStatus.APPROVED,
                        created_at=current_time,
                        updated_at=current_time
                    )
                    merge_records.append(new_merge_record)
            
            # Add all merge records at once
            db_m.add_all(merge_records)
            logger.info(f"Created {len(merge_records)} SiteCurationMerge records")
        
        # 4. Update SiteCurationMaster for ALL children to MERGED status in bulk
        if all_child_kitsa_ids:
            update_master_stmt = (
                update(SiteCurationMaster)
                .where(SiteCurationMaster.kitsa_id.in_(all_child_kitsa_ids))
                .values(action_type=CurationStatus.MERGED)
            )
            master_result = await db_m.execute(update_master_stmt)
            masters_updated = master_result.rowcount
            logger.info(f"Updated {masters_updated} SiteCurationMaster records to MERGED")
        
        # 5. Transfer ALL CTGov mappings from all children to their respective parents
        # Build a CASE statement for bulk update: WHEN child_id THEN parent_id
        # PostgreSQL has a parameter limit of 32,767, so batch if needed (2 params per site: condition + value)
        total_mappings_transferred = 0
        if all_child_site_ids:
            from sqlalchemy import case
            
            # Build child_id -> parent_id mapping for all children
            child_to_parent_map = {}
            for parent_id, child_ids in parent_to_children.items():
                for child_id in child_ids:
                    child_to_parent_map[child_id] = parent_id
            
            # Batch the updates to avoid hitting PostgreSQL parameter limit
            # Safe batch size: 10,000 sites (= 20,000 parameters, well under 32,767 limit)
            BATCH_SIZE = 10000
            all_child_list = list(all_child_site_ids)
            
            for i in range(0, len(all_child_list), BATCH_SIZE):
                batch_child_ids = all_child_list[i:i + BATCH_SIZE]
                
                # Build case conditions for this batch
                case_conditions = []
                for child_id in batch_child_ids:
                    parent_id = child_to_parent_map[child_id]
                    case_conditions.append((KitsaCtGovSiteMapping.site_id == child_id, parent_id))
                
                # Execute bulk update with CASE for this batch
                update_mappings_stmt = (
                    update(KitsaCtGovSiteMapping)
                    .where(KitsaCtGovSiteMapping.site_id.in_(batch_child_ids))
                    .values(
                        site_id=case(*case_conditions, else_=KitsaCtGovSiteMapping.site_id),
                        updated_at=current_time
                    )
                )
                mappings_result = await db_m.execute(update_mappings_stmt)
                batch_count = mappings_result.rowcount
                total_mappings_transferred += batch_count
                
                if len(all_child_list) > BATCH_SIZE:
                    logger.info(f"Batch {i//BATCH_SIZE + 1}: Transferred {batch_count} CTGov mappings")
            
            logger.info(f"Transferred {total_mappings_transferred} CTGov mappings total")
        
        # 6. Mark ALL parent sites as is_parent = True in bulk
        if all_parent_site_ids:
            update_parents_stmt = (
                update(KitsaSite)
                .where(KitsaSite.id.in_(all_parent_site_ids))
                .values(is_parent=True)
            )
            await db_m.execute(update_parents_stmt)
            logger.info(f"Marked {len(all_parent_site_ids)} parent sites as is_parent=True")
        
        # 7. Delete ALL child sites from KitsaSite table in bulk
        if all_child_site_ids:
            delete_children_stmt = delete(KitsaSite).where(KitsaSite.id.in_(all_child_site_ids))
            children_result = await db_m.execute(delete_children_stmt)
            children_deleted = children_result.rowcount
            
            # Verify all children were deleted
            if children_deleted != len(all_child_site_ids):
                error_msg = f"Expected to delete {len(all_child_site_ids)} child sites but only deleted {children_deleted}"
                logger.error(error_msg)
                raise Exception(error_msg)
            
            logger.info(f"Deleted {children_deleted} child KitsaSite records")
        
        # Flush to ensure all operations are executed before verification
        await db_m.flush()
        
        # === CRITICAL VERIFICATION: Ensure consistency before commit ===
        
        # 1. Verify all child SiteCurationMaster records are marked as MERGED
        if all_child_kitsa_ids:
            verify_master_query = (
                select(func.count(SiteCurationMaster.id))
                .where(
                    and_(
                        SiteCurationMaster.kitsa_id.in_(all_child_kitsa_ids),
                        SiteCurationMaster.action_type != CurationStatus.MERGED
                    )
                )
            )
            master_not_merged_result = await db_m.execute(verify_master_query)
            master_not_merged_count = master_not_merged_result.scalar()
            
            if master_not_merged_count > 0:
                error_msg = f"VERIFICATION FAILED: {master_not_merged_count} child SiteCurationMaster records are not marked as MERGED"
                logger.error(error_msg)
                raise Exception(error_msg)
            
            logger.info(f"Verified: All {len(all_child_kitsa_ids)} child SiteCurationMaster records are marked as MERGED")
        
        # 2. Verify all child KitsaSite records are deleted
        if all_child_site_ids:
            verify_children_query = (
                select(func.count(KitsaSite.id))
                .where(KitsaSite.id.in_(all_child_site_ids))
            )
            remaining_children_result = await db_m.execute(verify_children_query)
            remaining_children_count = remaining_children_result.scalar()
            
            if remaining_children_count > 0:
                error_msg = f"VERIFICATION FAILED: {remaining_children_count} child KitsaSite records still exist after deletion"
                logger.error(error_msg)
                raise Exception(error_msg)
            
            logger.info(f"Verified: All {len(all_child_site_ids)} child KitsaSite records are deleted")
        
        # 3. Verify all parent sites are marked as is_parent = True
        if all_parent_site_ids:
            verify_parents_query = (
                select(func.count(KitsaSite.id))
                .where(
                    and_(
                        KitsaSite.id.in_(all_parent_site_ids),
                        KitsaSite.is_parent == True
                    )
                )
            )
            parents_marked_result = await db_m.execute(verify_parents_query)
            parents_marked_count = parents_marked_result.scalar()
            
            if parents_marked_count != len(all_parent_site_ids):
                error_msg = f"VERIFICATION FAILED: Expected {len(all_parent_site_ids)} parents marked, found {parents_marked_count}"
                logger.error(error_msg)
                raise Exception(error_msg)
            
            logger.info(f"Verified: All {len(all_parent_site_ids)} parent sites are marked as is_parent=True")
        
        # 4. Verify no child sites still have CTGov mappings pointing to them
        if all_child_site_ids:
            verify_mappings_query = (
                select(func.count(KitsaCtGovSiteMapping.id))
                .where(KitsaCtGovSiteMapping.site_id.in_(all_child_site_ids))
            )
            remaining_child_mappings_result = await db_m.execute(verify_mappings_query)
            remaining_child_mappings_count = remaining_child_mappings_result.scalar()
            
            if remaining_child_mappings_count > 0:
                error_msg = f"VERIFICATION FAILED: {remaining_child_mappings_count} CTGov mappings still point to child sites"
                logger.error(error_msg)
                raise Exception(error_msg)
            
            logger.info(f"Verified: No CTGov mappings point to child sites (all {total_mappings_transferred} transferred to parents)")
        
        # 5. Verify all new SiteCurationMerge records are created with correct targets (if not skipped)
        if not skip_merge_records and all_child_kitsa_ids:
            verify_merge_records_query = (
                select(func.count(SiteCurationMerge.id))
                .where(
                    and_(
                        SiteCurationMerge.kitsa_id.in_(all_child_kitsa_ids),
                        SiteCurationMerge.is_current == True,
                        SiteCurationMerge.status == CurationVerificationStatus.APPROVED
                    )
                )
            )
            merge_records_count_result = await db_m.execute(verify_merge_records_query)
            merge_records_count = merge_records_count_result.scalar()
            
            if merge_records_count != len(all_child_kitsa_ids):
                error_msg = f"VERIFICATION FAILED: Expected {len(all_child_kitsa_ids)} merge records, found {merge_records_count}"
                logger.error(error_msg)
                raise Exception(error_msg)
            
            logger.info(f"Verified: All {merge_records_count} SiteCurationMerge records created with correct targets")
        
        # All verifications passed - safe to commit
        logger.info("All verifications passed - bulk merge is consistent and ready for commit")
        
        # Build response
        logger.info(f"Successfully merged {len(merge_groups)} groups ({len(all_child_site_ids)} total children into {len(all_parent_site_ids)} parents)")
        
        return {
            "success": True,
            "message": f"Successfully merged {len(merge_groups)} groups ({len(all_child_site_ids)} children into {len(all_parent_site_ids)} parents)",
            "total_groups": len(merge_groups),
            "total_parent_sites": len(all_parent_site_ids),
            "total_child_sites": len(all_child_site_ids),
            "total_mappings_transferred": total_mappings_transferred,
            "children_deleted": children_deleted,
            "masters_updated": masters_updated,
            "redirected_children": redirected_children,
            "site_selection_updates": site_selection_updates,
            "site_selection_deletes": site_selection_deletes,
            "parent_site_ids": all_parent_site_ids
        }
        
    except Exception as e:
        logger.error(f"Error in bulk_merge_sites_without_approval: {str(e)}")
        return {
            "success": False,
            "error": f"Database error: {str(e)}"
        }


async def merge_sites_without_approval(
    db_m: Session,
    db_t: Session,
    child_site_ids: List[int],
    parent_site_id: int,
    reason: str, 
    merged_by: int,
    skip_merge_records: bool = False,
    skip_stats_recalc: bool = False
) -> Dict[str, Any]:
    """
    Merge multiple child sites into a single parent site immediately without approval workflow (for admin/legacy use)
    Optimized for bulk operations - can handle multiple children per parent
    Follows the same logic as the approval workflow but executes immediately
    
    NOTE: For processing many groups at once, use bulk_merge_sites_without_approval instead
    
    Args:
        db_m: Database session (website/curation DB)
        db_t: Portal database session (used for MySiteSelectionSites queries)
        child_site_ids: List of child site IDs to merge into parent
        parent_site_id: Parent site ID to merge into
        reason: Reason for merge
        merged_by: User ID performing the merge
        skip_merge_records: If True, skip creating new SiteCurationMerge records 
                           (used when approve handler manages them separately)
        skip_stats_recalc: If True, skip recalculating statistics (for bulk deferred processing)
        
    Returns:
        dict: Result dictionary with success status and details
    """
    try:
        # Validate inputs
        if not child_site_ids:
            return {
                "success": False,
                "error": "No child site IDs provided"
            }
        
        if parent_site_id in child_site_ids:
            return {
                "success": False,
                "error": f"Parent site ID {parent_site_id} cannot be in child site IDs list"
            }
        
        try:
            # Get all sites (parent + children) in a single query for efficiency
            all_site_ids = [parent_site_id] + child_site_ids
            all_sites_query = select(KitsaSite).where(KitsaSite.id.in_(all_site_ids))
            all_sites_result = await db_m.execute(all_sites_query)
            all_sites = all_sites_result.scalars().all()
            
            # Separate parent and child sites
            sites_by_id = {site.id: site for site in all_sites}
            parent_site = sites_by_id.get(parent_site_id)
            child_sites = [sites_by_id[child_id] for child_id in child_site_ids if child_id in sites_by_id]
            
            # Validate parent site exists
            if not parent_site:
                return {
                    "success": False,
                    "error": f"Parent site {parent_site_id} not found"
                }
            
            # Validate all child sites exist
            existing_child_ids = {site.id for site in child_sites}
            missing_child_ids = set(child_site_ids) - existing_child_ids
            
            if missing_child_ids:
                return {
                    "success": False,
                    "error": f"Child sites not found: {sorted(missing_child_ids)}"
                }
            
            # Extract all child kitsa_ids for bulk operations
            child_kitsa_ids = [site.kitsa_id for site in child_sites]
            parent_kitsa_id = parent_site.kitsa_id
            
            current_time = datetime.now(timezone.utc)
            
            # 0. Update MySiteSelectionSites references BEFORE merging to prevent cascade deletion
            # Find all MySiteSelectionSites records that reference child sites
            site_selection_updates = 0
            site_selection_deletes = 0
            
            child_selection_query = select(MySiteSelectionSites).where(
                MySiteSelectionSites.site_id.in_(child_site_ids)
            )
            child_selection_result = await db_t.execute(child_selection_query)
            child_site_selection_records = child_selection_result.scalars().all()
            
            if child_site_selection_records:
                for record in child_site_selection_records:
                    # Check if parent site already exists for this (trial_id, module_id)
                    check_query = select(MySiteSelectionSites).where(
                        MySiteSelectionSites.trial_id == record.trial_id,
                        MySiteSelectionSites.module_id == record.module_id,
                        MySiteSelectionSites.site_id == parent_site_id
                    )
                    check_result = await db_t.execute(check_query)
                    existing_parent_record = check_result.scalar_one_or_none()
                    
                    if existing_parent_record:
                        # Parent already exists - merge tags/notes and delete duplicate child record
                        if record.tags:
                            existing_tags = set(existing_parent_record.tags or [])
                            new_tags = set(record.tags)
                            existing_parent_record.tags = list(existing_tags | new_tags)
                        
                        if record.notes:
                            if existing_parent_record.notes:
                                existing_parent_record.notes += f"\n---\n{record.notes}"
                            else:
                                existing_parent_record.notes = record.notes
                        
                        await db_t.delete(record)
                        site_selection_deletes += 1
                    else:
                        # No parent record - update child to point to parent
                        record.site_id = parent_site_id
                        site_selection_updates += 1
                
                if site_selection_updates > 0 or site_selection_deletes > 0:
                    logger.info(
                        f"Updated MySiteSelectionSites: {site_selection_updates} records updated, "
                        f"{site_selection_deletes} duplicates deleted"
                    )
            
            # 1. Handle chain merging - check if any children were previously parents and update in bulk
            existing_children_query = select(SiteCurationMerge).where(
                and_(
                    SiteCurationMerge.target_kitsa_id.in_(child_kitsa_ids),
                    SiteCurationMerge.status == CurationVerificationStatus.APPROVED
                )
            )
            existing_children_result = await db_m.execute(existing_children_query)
            existing_children = existing_children_result.scalars().all()
            
            # Update all previous children to point to the new parent in bulk
            redirected_children = 0
            if existing_children:
                existing_children_ids = [child_record.id for child_record in existing_children]
                update_children_stmt = (
                    update(SiteCurationMerge)
                    .where(SiteCurationMerge.id.in_(existing_children_ids))
                    .values(target_kitsa_id=parent_kitsa_id)
                )
                redirect_result = await db_m.execute(update_children_stmt)
                redirected_children = redirect_result.rowcount
                
                logger.info(f"Updated {redirected_children} merge chain records to point to {parent_kitsa_id}")
            
            # 2. Set existing SiteCurationMerge records for ALL children to is_current = False in bulk
            update_merge_stmt = (
                update(SiteCurationMerge)
                .where(
                    and_(
                        SiteCurationMerge.kitsa_id.in_(child_kitsa_ids),
                        SiteCurationMerge.is_current == True
                    )
                )
                .values(is_current=False)
            )
            await db_m.execute(update_merge_stmt)
            
            # 3. Add new SiteCurationMerge records for all children with APPROVED status
            # Skip this step if caller will manage merge records separately (e.g., approve handler)
            if not skip_merge_records:
                merge_records = []
                for child_site in child_sites:
                    new_merge_record = SiteCurationMerge(
                        kitsa_id=child_site.kitsa_id,
                        target_kitsa_id=parent_kitsa_id,
                        is_current=True,
                        change_reason=reason,
                        status=CurationVerificationStatus.APPROVED,
                        created_at=current_time,
                        updated_at=current_time
                    )
                    merge_records.append(new_merge_record)
                
                # Add all merge records at once
                db_m.add_all(merge_records)
            
            # 4. Update SiteCurationMaster for ALL children to MERGED status in bulk
            update_master_stmt = (
                update(SiteCurationMaster)
                .where(SiteCurationMaster.kitsa_id.in_(child_kitsa_ids))
                .values(action_type=CurationStatus.MERGED)
            )
            master_result = await db_m.execute(update_master_stmt)
            masters_updated = master_result.rowcount
            
            # 5. Transfer ALL CTGov mappings from all children to parent in one bulk operation
            update_mappings_stmt = (
                update(KitsaCtGovSiteMapping)
                .where(KitsaCtGovSiteMapping.site_id.in_(child_site_ids))
                .values(
                    site_id=parent_site_id,
                    updated_at=current_time
                )
            )
            mappings_result = await db_m.execute(update_mappings_stmt)
            total_mappings_transferred = mappings_result.rowcount
            
            # 6. Mark parent site as is_parent = True
            update_parent_stmt = (
                update(KitsaSite)
                .where(KitsaSite.id == parent_site_id)
                .values(is_parent=True)
            )
            await db_m.execute(update_parent_stmt)
            
            # 7. Delete all child sites from KitsaSite table (they should no longer appear)
            delete_children_stmt = delete(KitsaSite).where(KitsaSite.id.in_(child_site_ids))
            children_result = await db_m.execute(delete_children_stmt)
            children_deleted = children_result.rowcount
            
            # Verify all children were deleted
            if children_deleted != len(child_sites):
                error_msg = f"Expected to delete {len(child_sites)} child sites but only deleted {children_deleted}"
                logger.error(error_msg)
                raise Exception(error_msg)
            
            logger.info(f"Deleted {children_deleted} child KitsaSite records")
            
            # 8. Recalculate conditions, sponsors, and statistics for parent (unless skipped for bulk processing)
            if not skip_stats_recalc:
                statistics_result = await recalculate_site_statistics(db_m, parent_site_id)
                if not statistics_result["success"]:
                    logger.warning(f"Failed to recalculate helper tables and statistics for parent site {parent_site_id}: {statistics_result.get('error')}")
                else:
                    logger.info(f"Recalculated {statistics_result.get('conditions_count', 0)} conditions, {statistics_result.get('sponsors_count', 0)} sponsors, and statistics for parent site {parent_site_id}")
            
            # Flush to ensure all operations are executed before verification
            await db_m.flush()
            
            # CRITICAL VERIFICATION: Query database to ensure consistency before commit
            # 1. Verify all child SiteCurationMaster records are marked as MERGED
            verify_master_query = (
                select(func.count(SiteCurationMaster.id))
                .where(
                    and_(
                        SiteCurationMaster.kitsa_id.in_(child_kitsa_ids),
                        SiteCurationMaster.action_type != CurationStatus.MERGED
                    )
                )
            )
            master_not_merged_result = await db_m.execute(verify_master_query)
            master_not_merged_count = master_not_merged_result.scalar()
            
            if master_not_merged_count > 0:
                error_msg = f"VERIFICATION FAILED: {master_not_merged_count} child SiteCurationMaster records are not marked as MERGED"
                logger.error(error_msg)
                raise Exception(error_msg)
            
            logger.info(f"Verified: All {len(child_kitsa_ids)} child SiteCurationMaster records are marked as MERGED")
            
            # 2. Verify all child KitsaSite records are deleted
            verify_children_query = (
                select(func.count(KitsaSite.id))
                .where(KitsaSite.id.in_(child_site_ids))
            )
            remaining_children_result = await db_m.execute(verify_children_query)
            remaining_children_count = remaining_children_result.scalar()
            
            if remaining_children_count > 0:
                error_msg = f"VERIFICATION FAILED: {remaining_children_count} child KitsaSite records still exist after deletion"
                logger.error(error_msg)
                raise Exception(error_msg)
            
            logger.info(f"Verified: All {len(child_site_ids)} child KitsaSite records are deleted")
            
            # 3. Verify parent site is marked as is_parent = True
            verify_parent_query = (
                select(KitsaSite.is_parent)
                .where(KitsaSite.id == parent_site_id)
            )
            parent_is_parent_result = await db_m.execute(verify_parent_query)
            parent_is_parent = parent_is_parent_result.scalar()
            
            if not parent_is_parent:
                error_msg = f"VERIFICATION FAILED: Parent site {parent_site_id} is not marked as is_parent=True"
                logger.error(error_msg)
                raise Exception(error_msg)
            
            logger.info(f"Verified: Parent site {parent_site_id} is marked as is_parent=True")
            
            # 4. Verify no child sites still have CTGov mappings pointing to them
            verify_mappings_query = (
                select(func.count(KitsaCtGovSiteMapping.id))
                .where(KitsaCtGovSiteMapping.site_id.in_(child_site_ids))
            )
            remaining_child_mappings_result = await db_m.execute(verify_mappings_query)
            remaining_child_mappings_count = remaining_child_mappings_result.scalar()
            
            if remaining_child_mappings_count > 0:
                error_msg = f"VERIFICATION FAILED: {remaining_child_mappings_count} CTGov mappings still point to child sites"
                logger.error(error_msg)
                raise Exception(error_msg)
            
            logger.info(f"Verified: No CTGov mappings point to child sites (all {total_mappings_transferred} transferred to parent)")
            
            # 5. Verify all new SiteCurationMerge records are created with correct target (if not skipped)
            if not skip_merge_records:
                verify_merge_records_query = (
                    select(func.count(SiteCurationMerge.id))
                    .where(
                        and_(
                            SiteCurationMerge.kitsa_id.in_(child_kitsa_ids),
                            SiteCurationMerge.target_kitsa_id == parent_kitsa_id,
                            SiteCurationMerge.is_current == True,
                            SiteCurationMerge.status == CurationVerificationStatus.APPROVED
                        )
                    )
                )
                merge_records_count_result = await db_m.execute(verify_merge_records_query)
                merge_records_count = merge_records_count_result.scalar()
                
                if merge_records_count != len(child_kitsa_ids):
                    error_msg = f"VERIFICATION FAILED: Expected {len(child_kitsa_ids)} merge records, found {merge_records_count}"
                    logger.error(error_msg)
                    raise Exception(error_msg)
                
                logger.info(f"Verified: All {merge_records_count} SiteCurationMerge records created with correct target")
            
            # All verifications passed - safe to commit
            logger.info("All verifications passed - merge is consistent and ready for commit")
            
            # Build successful merges list for response
            successful_merges = [
                {
                    "child_site_id": site.id,
                    "child_kitsa_id": site.kitsa_id,
                    "parent_site_id": parent_site_id,
                    "parent_kitsa_id": parent_kitsa_id,
                    "child_profile_id": site.profile_id,
                    "parent_profile_id": parent_site.profile_id,
                    "merged_at": current_time
                }
                for site in child_sites
            ]
            
            logger.info(f"Successfully merged {len(child_site_ids)} sites into {parent_site_id} (marked as parent, {total_mappings_transferred} mappings transferred, {children_deleted} children deleted, {masters_updated} masters updated, {redirected_children} chains redirected)")
            
        except Exception as e:
            await db_m.rollback()
            logger.error(f"Error in bulk merge operation: {e}")
            return {
                "success": False,
                "error": f"Database error during merge: {str(e)}"
            }
        
        return {
            "success": True,
            "message": f"Successfully merged {len(child_site_ids)} sites into {parent_site_id}",
            "successful_merges": successful_merges,
            "failed_merges": [],
            "parent_site_id": parent_site_id,
            "total_requested": len(child_site_ids),
            "total_successful": len(child_site_ids),
            "total_failed": 0,
            "total_mappings_transferred": total_mappings_transferred,
            "children_deleted": children_deleted,
            "masters_updated": masters_updated,
            "redirected_children": redirected_children,
            "site_selection_updates": site_selection_updates,
            "site_selection_deletes": site_selection_deletes
        }
        
    except Exception as e:
        logger.error(f"Error in merge_sites_without_approval: {str(e)}")
        return {
            "success": False,
            "error": f"Database error: {str(e)}"
        }