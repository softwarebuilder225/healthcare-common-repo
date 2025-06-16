from sqlalchemy import select, update, and_
from sqlalchemy.orm import Session
from datetime import datetime, timezone
import logging
from typing import List, Dict, Any, Optional, Union
from decimal import Decimal

from common.sqlalchemy_models.sites.site import KitsaSite, KitsaSiteNameLocation
from common.sqlalchemy_models.sites.curation import (
    SiteCurationMaster, 
    SiteCurationVisibility, 
    SiteCurationName,
    SiteCurationLocation,
    SiteCurationCoordinates,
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


async def rename_sites_without_approval(db: Session, site_renames: List[Dict[str, Union[int, str]]], reason: str, renamed_by: int) -> Dict[str, Any]:
    """
    Rename multiple sites immediately without approval workflow (for admin/legacy use)
    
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
    
    Args:
        db: Database session
        site_locations: List of dictionaries with site_id and location data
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
                if current_location:
                    old_location = {
                        "address": current_location.address,
                        "address2": current_location.address2,
                        "city": current_location.city,
                        "state": current_location.state,
                        "zip": current_location.zip,
                        "country": current_location.country
                    }

                # Extract location fields (including None values)
                address = site_location_item.get("address")
                address2 = site_location_item.get("address2")
                city = site_location_item.get("city")
                state = site_location_item.get("state")
                zip = site_location_item.get("zip")
                country = site_location_item.get("country")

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
                
                # Update the site location in KitsaSiteNameLocation
                update_site_location_stmt = (
                    update(KitsaSiteNameLocation)
                    .where(KitsaSiteNameLocation.site_id == site_id)
                    .values(
                        address=address,
                        address2=address2,
                        city=city,
                        state=state,
                        zip=zip,
                        country=country
                    )
                )
                await db.execute(update_site_location_stmt)
                
                successful_updates.append({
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
                })
                
                logger.info(f"Successfully updated location for site {site_id} (kitsa_id: {kitsa_id}) by user {updated_by}")
                
            except Exception as e:
                failed_updates.append({
                    "site_id": site_location_item.get("site_id"),
                    "location_data": site_location_item,
                    "error": f"Error processing site {site_location_item.get('site_id')}: {str(e)}"
                })
                logger.error(f"Error updating location for site {site_location_item.get('site_id')}: {str(e)}")
        
        return {
            "success": len(successful_updates) > 0,
            "message": f"Updated location for {len(successful_updates)} sites, {len(failed_updates)} failed",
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


def merge_sites_with_curation():
    pass