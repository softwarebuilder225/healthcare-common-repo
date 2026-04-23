import logging
import os
from typing     import List, Dict, Any, Optional, Tuple
from sqlalchemy import select, func, or_, and_, cast, String, Boolean

from common.db.dependencies                     import DBSession
from common.sqlalchemy_models.sites.site        import KitsaSite, KitsaSiteNameLocation, KitsaCtGovSiteMapping, OrganizationSiteAssociation, SiteMedia  
from common.sqlalchemy_models.sites.site_data   import  SiteDataCtGovTrials
from common.sqlalchemy_models.sites.enums       import MediaType
from common.sqlalchemy_models.sites.metrics     import SiteStatistics
from common.sqlalchemy_models.user.saved_sites  import UserSavedSite
from common.sqlalchemy_models.sites.helpers     import SiteConditions, SiteSponsors
from common.sqlalchemy_models.ctgov_clone       import Facilities, Studies

from common.nlq.entity_extraction               import extract_nlq_entities, get_or_create_nlq_result
from common.models.site_models                  import SiteStatusManager

logger = logging.getLogger(__name__)

class SiteFilterProcessor:
    """Common class to process filters for site queries for both map, list, and saved sites views"""
    
    def __init__(self, db: DBSession):
        self.db = db
        self.processed_filters = None  # Add this to store processed filters
    
    @staticmethod
    def _escape_like(value: str) -> str:
        """Escape LIKE/ILIKE wildcard characters in user-provided input.
        Prevents wildcard injection where a user could pass '%' to match everything."""
        return value.replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_')
    
    async def run_extract_nlq_entities(self, nlq_text: str) -> Dict[str, Any]:
        """
        Extract entities from natural language query using cached results or LLM
        Returns extracted condition and sponsor names
        """
        logger.info(f"Processing NLQ: {nlq_text}")
        
        # Get the model name from environment or use default
        from common.utils.config_settings import get_settings
        settings = get_settings()
        # model_name = os.environ.get("WEBSITE_MAP_NLQ_LLM_MODEL", settings.DEFAULT_LLM_MODEL)
        model_name = settings.DEFAULT_LLM_MODEL

        # Get cache duration from environment or use default (14 days)
        cache_days = int(os.environ.get("NLQ_CACHE_DAYS", "14"))
        
        # Use the central extract_nlq_entities function with database caching
        try:
            extracted = await extract_nlq_entities(
                nlq_text, 
                db=self.db,  # Pass the DB session for caching
                model_name=model_name,
                cache_days=cache_days
            )
            logger.info(f"Extracted entities from NLQ: {extracted}")
            return extracted
        except Exception as e:
            logger.error(f"Error in NLQ extraction: {str(e)}", exc_info=True)
            # Fallback to direct LLM call if there's an error with caching
            extracted = await extract_nlq_entities(
                nlq_text,
                db=None,  # No DB caching in fallback
                model_name=model_name
            )
            logger.info(f"Fallback extraction from NLQ: {extracted}")
            return extracted
    
    async def build_base_query(self, user_id: Optional[int] = None, for_saved_sites: bool = False):
        """Build the base query with site information and statistics"""
        
        user_trial_counts_lateral = (
            select(
                func.count(SiteDataCtGovTrials.id).label('user_added_trial_count')
            )
            .where(
                and_(
                    SiteDataCtGovTrials.site_id == KitsaSite.id,  # Correlated
                    SiteDataCtGovTrials.is_visible == True,
                    SiteDataCtGovTrials.from_user == True
                )
            )
            .correlate(KitsaSite)  # Make it a correlated subquery
            .scalar_subquery()
        )
        
        if for_saved_sites:
            # For saved sites, we start with UserSavedSite and join to sites
            base_fields = [
                UserSavedSite.id.label('saved_site_id'),
                UserSavedSite.site_id,
                UserSavedSite.tags,
                UserSavedSite.notes,
                UserSavedSite.created_at.label('saved_at'),
                UserSavedSite.updated_at.label('saved_updated_at'),
                KitsaSite.id,
                KitsaSite.profile_id,
                KitsaSite.kitsa_id,
                KitsaSite.is_verified,
                KitsaSite.is_ehr_connected,
                KitsaSite.is_parent,
                KitsaSite.profile_photo_thumbnail_url,
                KitsaSite.updated_at,
                KitsaSiteNameLocation.id.label('location_id'),
                KitsaSiteNameLocation.name,
                KitsaSiteNameLocation.address,
                KitsaSiteNameLocation.city,
                KitsaSiteNameLocation.state,
                KitsaSiteNameLocation.zip,
                KitsaSiteNameLocation.country,
                KitsaSiteNameLocation.latitude,
                KitsaSiteNameLocation.longitude,
                # Include the statistics we need
                SiteStatistics.recruiting_trials_count,
                SiteStatistics.unique_sponsors_count,
                SiteStatistics.unique_conditions_count,
                SiteStatistics.total_trials_count,
                SiteStatistics.all_conditions,
                SiteStatistics.all_sponsors,
                # Primary photo URL from LEFT JOIN
                SiteMedia.url.label('primary_photo_url'),
                # Always True for saved sites
                func.cast(True, Boolean).label("is_saved"),
                # Count of user-added trials from LATERAL correlated subquery
                func.coalesce(user_trial_counts_lateral, 0).label('user_added_trial_count')
            ]
            
            base_query = (
                select(*base_fields)
                .select_from(UserSavedSite)
                .join(KitsaSite, UserSavedSite.site_id == KitsaSite.id)
                .join(KitsaSiteNameLocation, KitsaSite.id == KitsaSiteNameLocation.site_id)
                .outerjoin(SiteStatistics, KitsaSite.id == SiteStatistics.site_id)
                # LEFT JOIN for primary photo - uses partial index for maximum speed
                .outerjoin(
                    SiteMedia,
                    and_(
                        SiteMedia.site_id == KitsaSite.id,
                        SiteMedia.is_primary == True,
                        SiteMedia.media_type == MediaType.PHOTO
                    )
                )
                .where(UserSavedSite.user_id == user_id)
            )
        else:
            # Start with fields common to both map and list views
            base_fields = [
                KitsaSite.id,
                KitsaSite.profile_id,
                KitsaSite.kitsa_id,
                KitsaSite.is_verified,
                KitsaSite.is_ehr_connected,
                KitsaSite.is_parent,
                KitsaSite.profile_photo_thumbnail_url,
                KitsaSite.updated_at,
                KitsaSiteNameLocation.id.label('location_id'),
                KitsaSiteNameLocation.name,
                KitsaSiteNameLocation.address,
                KitsaSiteNameLocation.city,
                KitsaSiteNameLocation.state,
                KitsaSiteNameLocation.zip,
                KitsaSiteNameLocation.country,
                KitsaSiteNameLocation.latitude,
                KitsaSiteNameLocation.longitude,
                # Include the statistics we need
                SiteStatistics.recruiting_trials_count,
                SiteStatistics.unique_sponsors_count,
                SiteStatistics.unique_conditions_count,
                SiteStatistics.total_trials_count.label('ctgov_trials_count'),
                SiteStatistics.all_conditions,
                SiteStatistics.all_sponsors,
                # Primary photo URL from LEFT JOIN
                SiteMedia.url.label('primary_photo_url'),
                # Count of user-added trials from LATERAL correlated subquery
                func.coalesce(user_trial_counts_lateral, 0).label('user_added_trial_count'),
                # Sum of ctgov and user-added trials
                (func.coalesce(SiteStatistics.total_trials_count, 0) + 
                 func.coalesce(user_trial_counts_lateral, 0)).label('total_trials_count')
                
            ]
            
            # If user_id is present, add information about saved sites (UserSavedSite)
            if user_id:
                # Create the new query with saved site information
                user_fields = base_fields + [
                    # Use func.bool to check if site is saved by the user
                    func.bool(UserSavedSite.id != None).label("is_saved")
                ]
                
                base_query = (
                    select(*user_fields)
                    .join(KitsaSiteNameLocation, KitsaSite.id == KitsaSiteNameLocation.site_id)
                    .outerjoin(SiteStatistics, KitsaSite.id == SiteStatistics.site_id)
                    # LEFT JOIN for primary photo - uses partial index for maximum speed
                    .outerjoin(
                        SiteMedia,
                        and_(
                            SiteMedia.site_id == KitsaSite.id,
                            SiteMedia.is_primary == True,
                            SiteMedia.media_type == MediaType.PHOTO
                        )
                    )
                    # Left join with UserSavedSite to check if the site is saved by this user
                    .outerjoin(
                        UserSavedSite, 
                        and_(
                            UserSavedSite.site_id == KitsaSite.id,
                            UserSavedSite.user_id == user_id
                        )
                    )
                )
            else:
                # Add is_saved = False when no user_id is provided
                base_fields = base_fields + [
                    # Include is_saved as False when no user is logged in
                    func.cast(False, Boolean).label("is_saved")
                ]
                
                # Base query joining with site location and statistics
                base_query = (
                    select(*base_fields)
                    .join(KitsaSiteNameLocation, KitsaSite.id == KitsaSiteNameLocation.site_id)
                    # Left join with SiteStatistics to ensure we get all sites even if they don't have statistics
                    .outerjoin(SiteStatistics, KitsaSite.id == SiteStatistics.site_id)
                    # LEFT JOIN for primary photo - uses partial index for maximum speed
                    .outerjoin(
                        SiteMedia,
                        and_(
                            SiteMedia.site_id == KitsaSite.id,
                            SiteMedia.is_primary == True,
                            SiteMedia.media_type == MediaType.PHOTO
                        )
                    )
                )
        
        return base_query

    async def apply_bounding_box_filter(self, query, min_lat: float, min_lon: float, max_lat: float, max_lon: float):
        """Apply bounding box filter using PostGIS && operator (uses GIST index on ST_MakePoint)"""
        point = func.ST_SetSRID(
            func.ST_MakePoint(KitsaSiteNameLocation.longitude, KitsaSiteNameLocation.latitude),
            4326
        )
        envelope = func.ST_MakeEnvelope(min_lon, min_lat, max_lon, max_lat, 4326)
        query = query.filter(point.op('&&')(envelope))
        return query
    
    async def process_filters(self, filters: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Process filters and return the processed version"""
        if not filters:
            return {}
            
        # Create a copy to avoid modifying the original
        processed = filters.copy()
            
        # Process NLQ and convert it to structured filters
        if nlq := processed.get("nlq"):
            # Extract entities from natural language query
            extracted = await self.run_extract_nlq_entities(nlq)
            
            # Add extracted conditions and sponsors to the filters
            if "conditions" in extracted and extracted["conditions"] is not None:
                # Convert conditions to list if it's a string
                if "conditions" in processed:
                    if isinstance(processed["conditions"], str):
                        processed["conditions"] = [processed["conditions"]]
                else:
                    processed["conditions"] = []
                
                # Now safely extend the list
                processed["conditions"].extend(extracted.get("conditions", []))
                
            if "sponsors" in extracted and extracted["sponsors"] is not None:
                # Convert sponsors to list if it's a string
                if "sponsors" in processed:
                    if isinstance(processed["sponsors"], str):
                        processed["sponsors"] = [processed["sponsors"]]
                else:
                    processed["sponsors"] = []
                
                # Now safely extend the list
                processed["sponsors"].extend(extracted.get("sponsors", []))
            
            # Extract recruitment status if present in NLQ
            if "recruitment_status" in extracted:
                recruit_status = extracted.get("recruitment_status")
                if recruit_status and isinstance(recruit_status, str):
                    # Uppercase for consistent matching
                    processed["recruit_status"] = recruit_status.upper()
            
            # Copy over additional location-related fields
            location_fields = ["city", "state", "zip", "country"]
            for field in location_fields:
                if field in extracted and extracted[field] is not None:
                    processed[field] = extracted[field]
        
        # Also ensure that conditions and sponsors are always lists for other filters
        if "conditions" in processed and isinstance(processed["conditions"], str):
            processed["conditions"] = [processed["conditions"]]
        if "sponsors" in processed and isinstance(processed["sponsors"], str):
            processed["sponsors"] = [processed["sponsors"]]
        
        if "recruit_status" in processed and processed["recruit_status"] is not None:
            processed["recruit_status"] = processed["recruit_status"].upper()
        
        return processed

    def _build_trial_centric_subquery(self, processed_filters: Dict[str, Any]) -> Optional[select]:
        """
        Build an OPTIMIZED trial-centric subquery using helper tables (SiteConditions/SiteSponsors).
        
        OPTIMIZED for real production data:
        - 724K sites, median 1 condition per site, 710K total condition rows
        - Use INNER JOIN with helper tables (most efficient for this distribution)
        - Helper tables are essentially 1:1 with sites, making joins very fast
        """
        # Extract trial-related filters
        conditions = processed_filters.get("conditions", [])
        sponsors = processed_filters.get("sponsors", [])
        recruit_status = processed_filters.get("recruit_status")
        nct_id = processed_filters.get("nct_id")
        
        # If no trial-related filters, return None
        if not any([conditions, sponsors, recruit_status, nct_id]):
            return None
        
        # Start with base site_id selection
        base_query = select(KitsaSite.id.label('site_id')).select_from(KitsaSite)
        
        # FAST PATH: Join helper tables for conditions (710K rows total, very fast)
        if conditions:
            # For multiple conditions, use separate JOINs (PostgreSQL optimizes this well)
            for i, condition in enumerate(conditions):
                alias = SiteConditions.__table__.alias(f'cond_{i}')
                base_query = base_query.join(
                    alias,
                    and_(
                        alias.c.site_id == KitsaSite.id,
                        alias.c.normalized_name.ilike(f"%{self._escape_like(condition.lower())}%", escape='\\')
                    )
                )
        
        # FAST PATH: Join helper tables for sponsors (710K rows total, very fast)
        if sponsors:
            # For multiple sponsors, use separate JOINs
            for i, sponsor in enumerate(sponsors):
                alias = SiteSponsors.__table__.alias(f'spons_{i}')
                base_query = base_query.join(
                    alias,
                    and_(
                        alias.c.site_id == KitsaSite.id,
                        alias.c.normalized_name.ilike(f"%{self._escape_like(sponsor.lower())}%", escape='\\')
                    )
                )
        
        # SLOW PATH: For NCT ID and recruitment status, add CTGov joins
        if nct_id or recruit_status:
            # Join through the mapping table to facilities
            base_query = base_query.join(
                KitsaCtGovSiteMapping,
                KitsaCtGovSiteMapping.site_id == KitsaSite.id
            ).join(
                Facilities,
                KitsaCtGovSiteMapping.ctgov_facility_id == Facilities.id
            )
            
            # Apply NCT ID filter (requires Studies join)
            if nct_id:
                base_query = base_query.join(
                    Studies,
                    Facilities.nct_id == Studies.nct_id
                ).where(Studies.nct_id.ilike(f"%{self._escape_like(nct_id.upper())}%", escape='\\'))
            
            # Apply recruitment status filter
            if recruit_status and SiteStatusManager.is_valid_status(recruit_status.upper()):
                base_query = base_query.where(
                    func.upper(Facilities.status) == recruit_status.upper()
                )
        
        # Return distinct site_ids
        return base_query.distinct()

        
    async def apply_filters(self, query, processed_filters: Optional[Dict[str, Any]] = None):
        """Apply filters to query including location, facility name, and trial-centric filters"""
        if not processed_filters:
            return query
        
        # OPTIMIZATION: Apply most selective filters first to reduce dataset size early

        # Apply site_id / kitsa_id FIRST - exact primary-key / unique-index lookups, maximally selective
        if site_id := processed_filters.get("site_id"):
            if isinstance(site_id, list):
                query = query.filter(KitsaSite.id.in_(site_id))
            else:
                query = query.filter(KitsaSite.id == int(site_id))

        if kitsa_id := processed_filters.get("kitsa_id"):
            if isinstance(kitsa_id, list):
                query = query.filter(KitsaSite.kitsa_id.in_(kitsa_id))
            else:
                query = query.filter(KitsaSite.kitsa_id == kitsa_id)

        if profile_id := processed_filters.get("profile_id"):
            if isinstance(profile_id, list):
                query = query.filter(KitsaSite.profile_id.in_(profile_id))
            else:
                query = query.filter(KitsaSite.profile_id == profile_id)

        # Apply org_id filter NEXT - often very selective
        # OPTIMIZED: Use single JOIN instead of multiple IN subqueries
        if org_id := processed_filters.get("org_id"):
            # Join OrganizationSiteAssociation once for all org-related filters
            query = query.join(
                OrganizationSiteAssociation,
                OrganizationSiteAssociation.site_id == KitsaSite.id
            ).filter(OrganizationSiteAssociation.org_id == org_id)
            
            # Apply org-specific filters directly on joined table (no subqueries)
            # Tags filter - use GIN-indexed array overlap operator (&&) for maximum speed
            if org_tags := processed_filters.get("org_tags"):
                if isinstance(org_tags, list) and org_tags:
                    query = query.filter(
                        OrganizationSiteAssociation.tags.overlap([tag.lower() for tag in org_tags])
                    )
            
            # Notes filter - search in organization notes directly
            if org_notes := processed_filters.get("org_notes"):
                query = query.filter(OrganizationSiteAssociation.notes.ilike(f"%{self._escape_like(org_notes)}%", escape='\\'))

            # is_public_only filter - restrict to publicly visible associations
            if processed_filters.get("is_public_only"):
                query = query.filter(OrganizationSiteAssociation.is_public == True)
        
        # Apply trial-centric filters EARLY - typically very selective for 750K sites

        # FAST PATH: is_recruiting_any_trial uses pre-computed SiteStatistics column.
        # SiteStatistics is already LEFT JOINed in the base query - zero extra joins.
        # Much faster than the CTGov join path used by recruit_status.
        if processed_filters.get("is_recruiting_any_trial"):
            query = query.filter(SiteStatistics.recruiting_trials_count > 0)

        trial_subquery = self._build_trial_centric_subquery(processed_filters)
        if trial_subquery is not None:
            query = query.filter(KitsaSite.id.in_(trial_subquery.scalar_subquery()))
        
        # Apply location filters - moderately selective, use indexed columns
        if state := processed_filters.get("state"):
            query = query.filter(func.lower(KitsaSiteNameLocation.state) == func.lower(state))
        
        if city := processed_filters.get("city"):
            query = query.filter(func.lower(KitsaSiteNameLocation.city) == func.lower(city))
            
        if zip_code := processed_filters.get("zip"):
            query = query.filter(func.lower(KitsaSiteNameLocation.zip) == func.lower(zip_code))

        if country := processed_filters.get("country"):
            if isinstance(country, list):
                # Use functional index on LOWER(country) for optimal performance
                country_values = [c.lower() for c in country]
                query = query.filter(func.lower(KitsaSiteNameLocation.country).in_(country_values))
            else:
                # Backward compatibility: handle single string value
                query = query.filter(func.lower(KitsaSiteNameLocation.country) == func.lower(country))
        
        # Apply facility name filter (ilike for partial matching) - less selective
        if facility_name := processed_filters.get("facility_name"):
            query = query.filter(KitsaSiteNameLocation.name.ilike(f"%{self._escape_like(facility_name)}%", escape='\\'))
        
        # Apply site_tags filter - check if any of the provided tags exist in site's tags array
        if site_tags := processed_filters.get("site_tags"):
            if isinstance(site_tags, list) and site_tags:
                # Convert input tags to lowercase for consistent comparison
                # (site_tags should be stored as lowercase in the database)
                site_tags_lower = [tag.lower() for tag in site_tags]
                
                # Use PostgreSQL array overlap operator for efficient matching
                query = query.filter(KitsaSite.site_tags.overlap(site_tags_lower))

        # Apply affiliated_groups filter
        if affiliated_groups := processed_filters.get("affiliated_groups"):
            if isinstance(affiliated_groups, list) and affiliated_groups:
                affiliated_groups_lower = [g.lower() for g in affiliated_groups]
                query = query.filter(KitsaSite.affiliated_groups.overlap(affiliated_groups_lower))

        return query

    async def apply_saved_site_filters(self, query, processed_filters: Optional[Dict[str, Any]] = None):
        """Apply saved site specific filters (search and tags)"""
        if not processed_filters:
            return query
            
        # Apply search filter - search in notes
        if search := processed_filters.get("search"):
            search_term = f"%{self._escape_like(search.lower())}%"
            query = query.filter(
                    func.lower(UserSavedSite.notes).like(search_term, escape='\\'),
            )
        
        # Apply tags filter - find records that contain any of the specified tags
        if tags := processed_filters.get("tags"):
            if isinstance(tags, list) and tags:
                # Create OR conditions for each tag using simple array-to-string conversion
                tag_conditions = []
                for tag in tags:
                    # Convert array to delimited string and check for exact matches
                    # Use word boundaries to avoid partial matches
                    tag_conditions.append(
                        func.array_to_string(UserSavedSite.tags, '§§§').ilike(f'%{self._escape_like(tag)}%', escape='\\')
                    )
                
                # Use OR to find records that match any of the specified tags
                if tag_conditions:
                    query = query.filter(or_(*tag_conditions))
            
        return query
    
    async def apply_pagination(self, query, page: int = 0, limit: int = 20):
        """
        Apply pagination to query
        
        Args:
            query: The SQLAlchemy query to paginate
            page: Page number (0-based)
            limit: Results per page
            
        Returns:
            Paginated query
        """
        # Calculate offset from page (0-based) and limit
        offset = page * limit
        return query.offset(offset).limit(limit)
    
    async def apply_sorting(self, query, sort_by: str = None, sort_dir: str = "asc", for_saved_sites: bool = False, for_map: bool = False):
        """Apply sorting to query with different logic for map vs list views"""
        
        # Special sorting for map results: is_parent DESC, updated_at DESC, name ASC
        if for_map:
            return query.order_by(
                KitsaSite.is_parent.desc().nulls_last(),
                KitsaSite.updated_at.desc().nulls_last(),
                KitsaSiteNameLocation.name.asc()
            )
        
        # Regular list sorting logic (unchanged)
        if not sort_by:
            # Default sort by name
            return query.order_by(KitsaSiteNameLocation.name)
            
        # Define sort field mapping
        sort_fields = {
            "name": KitsaSiteNameLocation.name,
            "city": KitsaSiteNameLocation.city,
            "state": KitsaSiteNameLocation.state,
            "zip": KitsaSiteNameLocation.zip,
            "country": KitsaSiteNameLocation.country,
            "recruiting_trials_count": SiteStatistics.recruiting_trials_count,
            "total_trials_count": SiteStatistics.total_trials_count,
            "unique_sponsors_count": SiteStatistics.unique_sponsors_count,
            "unique_conditions_count": SiteStatistics.unique_conditions_count,
            "is_parent": KitsaSite.is_parent,
            "updated_at": KitsaSite.updated_at,
        }
        
        # Add saved site specific sort fields
        if for_saved_sites:
            sort_fields.update({
                "saved_at": UserSavedSite.created_at,
                "saved_updated_at": UserSavedSite.updated_at,
            })
        
        # Get sort field or default to name
        sort_field = sort_fields.get(sort_by, KitsaSiteNameLocation.name)
        
        # Apply sort direction
        if sort_dir.lower() == "desc":
            return query.order_by(sort_field.desc())
        else:
            return query.order_by(sort_field)
    
    async def query_sites(self,
                         processed_filters: Optional[Dict[str, Any]] = None,
                         bounds: Optional[Tuple[float, float, float, float]] = None,
                         user_id: Optional[int] = None,
                         page: Optional[int] = None,
                         limit: Optional[int] = None,
                         sort_by: Optional[str] = None,
                         sort_dir: Optional[str] = "asc",
                         for_saved_sites: bool = False,
                         for_map: bool = False,
                         include_org_association: bool = False,
                         include_total_count: bool = False) -> List:
        """
        Main entry point for querying sites with filtering, pagination and sorting
        
        Args:
            processed_filters: Dictionary of processed filters to apply
            bounds: Optional bounding box as (min_lon, min_lat, max_lon, max_lat)
            user_id: Optional user ID for saved sites
            page: Page number for pagination
            limit: Results per page
            sort_by: Field to sort by
            sort_dir: Sort direction (asc/desc)
            for_saved_sites: Whether this is for saved sites query
            for_map: Whether this is for map results (uses special sorting)
            include_org_association: Include org tags and notes (requires org_id filter)
            
        Returns:
            List of site objects
        """
        # Build base query
        query = await self.build_base_query(user_id, for_saved_sites=for_saved_sites)
        
        # Conditionally add org association fields if requested and org_id filter is present.
        # NOTE:
        # - We ONLY add the columns here.
        # - The actual JOIN to OrganizationSiteAssociation is performed in apply_filters
        #   when an org_id filter is present.
        # This avoids joining the same table twice, which was causing DuplicateAliasError.
        if include_org_association and processed_filters and processed_filters.get("org_id"):
            query = query.add_columns(
                OrganizationSiteAssociation.tags.label('org_tags'),
                OrganizationSiteAssociation.notes.label('org_notes'),
                OrganizationSiteAssociation.is_public.label('org_site_association_public')
            )
        
        # Apply bounding box filter if provided
        if bounds:
            min_lon, min_lat, max_lon, max_lat = bounds
            query = await self.apply_bounding_box_filter(query, min_lat, min_lon, max_lat, max_lon)
        
        # Apply other filters
        query = await self.apply_filters(query, processed_filters)
        
        # Apply saved site specific filters if needed
        if for_saved_sites:
            query = await self.apply_saved_site_filters(query, processed_filters)
        
        # Apply sorting
        query = await self.apply_sorting(query, sort_by, sort_dir, for_saved_sites=for_saved_sites, for_map=for_map)

        # Embed total row count via window function when requested.
        # Computed after all filters/sorts but before LIMIT — eliminates the separate
        # count_filtered_sites() round-trip. Read from result[0]._total_count in the caller.
        if include_total_count:
            query = query.add_columns(func.count().over().label('_total_count'))

        # Apply pagination if requested
        if page is not None and limit:
            query = await self.apply_pagination(query, page, limit)
        elif limit:
            # Just apply limit without pagination
            query = query.limit(limit)

        # Execute the query
        result = await self.db.execute(query)
        return result.all()
    
    async def query_sites_table_optimized(
        self,
        processed_filters: Optional[Dict[str, Any]] = None,
        bounds: Optional[Tuple[float, float, float, float]] = None,
        page: int = 0,
        limit: int = 20,
        sort_by: str = "parent_updated",
        sort_dir: str = "desc",
        include_org_association: bool = False,
    ) -> Tuple[List, int]:
        """
        Single-pass MATERIALIZED CTE query for the site list table view.

        sort_by="parent_updated" (default): multi-column sort —
          is_parent DESC NULLS LAST, updated_at DESC NULLS LAST, id ASC.
          The skinny CTE omits the site_locations join unless a bounds or
          location filter actually requires it.

        Any other sort_by value: single-column sort using sort_dir direction.

        Returns (rows, total_count). Empty page triggers a fallback count query.
        """
        _LOCATION_FILTER_KEYS = frozenset({"state", "city", "zip", "country", "facility_name"})
        _STATS_SORT_KEYS = frozenset({
            "recruiting_trials_count", "total_trials_count",
            "unique_sponsors_count", "unique_conditions_count",
        })
        _LOCATION_SORT_KEYS = frozenset({"name", "city", "state", "zip", "country"})

        is_multi_sort = (sort_by == "parent_updated")

        needs_location_for_filter = (
            bounds is not None
            or bool(processed_filters and any(processed_filters.get(k) for k in _LOCATION_FILTER_KEYS))
        )
        needs_location = needs_location_for_filter or (not is_multi_sort and sort_by in _LOCATION_SORT_KEYS)

        needs_stats = (
            bool(processed_filters and processed_filters.get("is_recruiting_any_trial"))
            or (not is_multi_sort and sort_by in _STATS_SORT_KEYS)
        )

        # ── Skinny filtered query ──────────────────────────────────────────────
        if is_multi_sort:
            skinny = (
                select(
                    KitsaSite.id.label("site_id"),
                    KitsaSite.is_parent.label("sort_is_parent"),
                    KitsaSite.updated_at.label("sort_updated_at"),
                )
                .select_from(KitsaSite)
            )
            if needs_location:
                skinny = skinny.join(KitsaSiteNameLocation, KitsaSite.id == KitsaSiteNameLocation.site_id)
        else:
            sort_fields = {
                "name":                     KitsaSiteNameLocation.name,
                "city":                     KitsaSiteNameLocation.city,
                "state":                    KitsaSiteNameLocation.state,
                "zip":                      KitsaSiteNameLocation.zip,
                "country":                  KitsaSiteNameLocation.country,
                "recruiting_trials_count":  SiteStatistics.recruiting_trials_count,
                "total_trials_count":       SiteStatistics.total_trials_count,
                "unique_sponsors_count":    SiteStatistics.unique_sponsors_count,
                "unique_conditions_count":  SiteStatistics.unique_conditions_count,
                "is_parent":                KitsaSite.is_parent,
                "updated_at":               KitsaSite.updated_at,
            }
            sort_field = sort_fields.get(sort_by, KitsaSiteNameLocation.name)
            skinny = (
                select(KitsaSite.id.label("site_id"), sort_field.label("sort_value"))
                .select_from(KitsaSite)
                .join(KitsaSiteNameLocation, KitsaSite.id == KitsaSiteNameLocation.site_id)
            )

        if needs_stats:
            skinny = skinny.join(SiteStatistics, KitsaSite.id == SiteStatistics.site_id)

        if bounds:
            min_lon, min_lat, max_lon, max_lat = bounds
            skinny = await self.apply_bounding_box_filter(skinny, min_lat, min_lon, max_lat, max_lon)

        skinny = await self.apply_filters(skinny, processed_filters)

        # ── MATERIALIZED CTE — filter runs exactly once ────────────────────────
        filtered_sites = (
            skinny.order_by(None)
            .cte("filtered_site_ids")
            .prefix_with("MATERIALIZED")
        )

        # ── Page CTE ──────────────────────────────────────────────────────────
        if is_multi_sort:
            page_sites = (
                select(
                    filtered_sites.c.site_id,
                    filtered_sites.c.sort_is_parent,
                    filtered_sites.c.sort_updated_at,
                )
                .select_from(filtered_sites)
                .order_by(
                    filtered_sites.c.sort_is_parent.desc().nulls_last(),
                    filtered_sites.c.sort_updated_at.desc().nulls_last(),
                    filtered_sites.c.site_id.asc(),
                )
                .limit(limit)
                .offset(page * limit)
                .cte("page_sites")
            )
            enrichment_order = [
                page_sites.c.sort_is_parent.desc().nulls_last(),
                page_sites.c.sort_updated_at.desc().nulls_last(),
                KitsaSite.id.asc(),
            ]
        else:
            sort_expr = (
                filtered_sites.c.sort_value.desc().nulls_last()
                if sort_dir.lower() == "desc"
                else filtered_sites.c.sort_value.asc().nulls_last()
            )
            page_sites = (
                select(filtered_sites.c.site_id, filtered_sites.c.sort_value)
                .select_from(filtered_sites)
                .order_by(sort_expr, filtered_sites.c.site_id.asc())
                .limit(limit)
                .offset(page * limit)
                .cte("page_sites")
            )
            enrichment_order = [
                page_sites.c.sort_value.desc().nulls_last()
                if sort_dir.lower() == "desc"
                else page_sites.c.sort_value.asc().nulls_last(),
                KitsaSite.id.asc(),
            ]

        # ── user_trial_counts CTE — runs on ≤limit IDs ────────────────────────
        user_trial_counts = (
            select(
                SiteDataCtGovTrials.site_id,
                func.count(SiteDataCtGovTrials.id).label("user_added_trial_count"),
            )
            .where(
                SiteDataCtGovTrials.site_id.in_(select(page_sites.c.site_id)),
                SiteDataCtGovTrials.is_visible == True,
                SiteDataCtGovTrials.from_user == True,
            )
            .group_by(SiteDataCtGovTrials.site_id)
            .cte("user_trial_counts")
        )

        # ── _total_count scalar subquery (reads from materialized CTE) ────────
        count_sq = (
            select(func.count().label("_total_count"))
            .select_from(filtered_sites)
            .scalar_subquery()
        )

        # ── Enrichment SELECT fields ──────────────────────────────────────────
        fields = [
            KitsaSite.id,
            KitsaSite.profile_id,
            KitsaSite.kitsa_id,
            KitsaSite.is_verified,
            KitsaSite.is_ehr_connected,
            KitsaSite.is_parent,
            KitsaSite.profile_photo_thumbnail_url,
            KitsaSite.updated_at,
            KitsaSiteNameLocation.id.label("location_id"),
            KitsaSiteNameLocation.name,
            KitsaSiteNameLocation.address,
            KitsaSiteNameLocation.city,
            KitsaSiteNameLocation.state,
            KitsaSiteNameLocation.zip,
            KitsaSiteNameLocation.country,
            KitsaSiteNameLocation.latitude,
            KitsaSiteNameLocation.longitude,
            SiteStatistics.recruiting_trials_count,
            SiteStatistics.unique_sponsors_count,
            SiteStatistics.unique_conditions_count,
            SiteStatistics.all_conditions,
            SiteStatistics.all_sponsors,
            SiteMedia.url.label("primary_photo_url"),
            func.coalesce(user_trial_counts.c.user_added_trial_count, 0).label("user_added_trial_count"),
            (
                func.coalesce(SiteStatistics.total_trials_count, 0)
                + func.coalesce(user_trial_counts.c.user_added_trial_count, 0)
            ).label("total_trials_count"),
            count_sq.label("_total_count"),
        ]

        org_id = processed_filters.get("org_id") if processed_filters else None
        if include_org_association and org_id:
            fields.extend([
                OrganizationSiteAssociation.tags.label("org_tags"),
                OrganizationSiteAssociation.notes.label("org_notes"),
                OrganizationSiteAssociation.is_public.label("org_site_association_public"),
            ])

        # ── Enrichment query: heavy joins on page rows only ───────────────────
        enrichment = (
            select(*fields)
            .select_from(page_sites)
            .join(KitsaSite, KitsaSite.id == page_sites.c.site_id)
            .join(KitsaSiteNameLocation, KitsaSite.id == KitsaSiteNameLocation.site_id)
            .outerjoin(SiteStatistics, KitsaSite.id == SiteStatistics.site_id)
            .outerjoin(
                SiteMedia,
                and_(
                    SiteMedia.site_id == KitsaSite.id,
                    SiteMedia.is_primary == True,
                    SiteMedia.media_type == MediaType.PHOTO,
                ),
            )
            .outerjoin(user_trial_counts, user_trial_counts.c.site_id == KitsaSite.id)
            .order_by(*enrichment_order)
        )

        if include_org_association and org_id:
            enrichment = enrichment.join(
                OrganizationSiteAssociation,
                and_(
                    OrganizationSiteAssociation.site_id == KitsaSite.id,
                    OrganizationSiteAssociation.org_id == org_id,
                ),
            )

        result = await self.db.execute(enrichment)
        rows = result.all()

        if rows:
            total_count = rows[0]._total_count
        else:
            # Empty page (beyond last page) — fallback count against skinny query.
            # This is a rare path; the MATERIALIZED CTE is not reusable across statements.
            fallback = select(func.count()).select_from(
                skinny.order_by(None).subquery("fallback_count")
            )
            total_count = (await self.db.execute(fallback)).scalar() or 0

        return rows, total_count

    async def query_sites_map_optimized(
        self,
        processed_filters: Optional[Dict[str, Any]] = None,
        bounds: Optional[Tuple[float, float, float, float]] = None,
        limit: int = 500,
    ) -> List:
        """
        Single-pass MATERIALIZED CTE query for the map tile view.

        Sort: is_parent DESC NULLS LAST, updated_at DESC NULLS LAST, id ASC.
        No total count. The skinny CTE omits the site_locations join unless
        bounds or a location filter actually requires it.
        """
        _LOCATION_FILTER_KEYS = frozenset({"state", "city", "zip", "country", "facility_name"})

        needs_location = (
            bounds is not None
            or bool(processed_filters and any(processed_filters.get(k) for k in _LOCATION_FILTER_KEYS))
        )

        skinny = (
            select(
                KitsaSite.id.label("site_id"),
                KitsaSite.is_parent.label("sort_is_parent"),
                KitsaSite.updated_at.label("sort_updated_at"),
            )
            .select_from(KitsaSite)
        )
        if needs_location:
            skinny = skinny.join(KitsaSiteNameLocation, KitsaSite.id == KitsaSiteNameLocation.site_id)

        if bounds:
            min_lon, min_lat, max_lon, max_lat = bounds
            skinny = await self.apply_bounding_box_filter(skinny, min_lat, min_lon, max_lat, max_lon)

        skinny = await self.apply_filters(skinny, processed_filters)

        # MATERIALIZED CTE — filter + bounds run exactly once
        filtered_sites = (
            skinny.order_by(None)
            .cte("filtered_site_ids")
            .prefix_with("MATERIALIZED")
        )

        # Top-N: is_parent DESC, updated_at DESC, id ASC
        page_sites = (
            select(
                filtered_sites.c.site_id,
                filtered_sites.c.sort_is_parent,
                filtered_sites.c.sort_updated_at,
            )
            .select_from(filtered_sites)
            .order_by(
                filtered_sites.c.sort_is_parent.desc().nulls_last(),
                filtered_sites.c.sort_updated_at.desc().nulls_last(),
                filtered_sites.c.site_id.asc(),
            )
            .limit(limit)
            .cte("page_sites")
        )

        # user_trial_counts — single GROUP BY on ≤limit IDs
        user_trial_counts = (
            select(
                SiteDataCtGovTrials.site_id,
                func.count(SiteDataCtGovTrials.id).label("user_added_trial_count"),
            )
            .where(
                SiteDataCtGovTrials.site_id.in_(select(page_sites.c.site_id)),
                SiteDataCtGovTrials.is_visible == True,
                SiteDataCtGovTrials.from_user == True,
            )
            .group_by(SiteDataCtGovTrials.site_id)
            .cte("user_trial_counts")
        )

        fields = [
            KitsaSite.id,
            KitsaSite.profile_id,
            KitsaSiteNameLocation.name,
            KitsaSiteNameLocation.city,
            KitsaSiteNameLocation.state,
            KitsaSiteNameLocation.zip,
            KitsaSiteNameLocation.latitude,
            KitsaSiteNameLocation.longitude,
            SiteStatistics.recruiting_trials_count,
            SiteStatistics.unique_sponsors_count,
            SiteStatistics.unique_conditions_count,
            func.coalesce(user_trial_counts.c.user_added_trial_count, 0).label("user_added_trial_count"),
            (
                func.coalesce(SiteStatistics.total_trials_count, 0)
                + func.coalesce(user_trial_counts.c.user_added_trial_count, 0)
            ).label("total_trials_count"),
            SiteMedia.url.label("primary_photo_url"),
        ]

        enrichment = (
            select(*fields)
            .select_from(page_sites)
            .join(KitsaSite, KitsaSite.id == page_sites.c.site_id)
            .join(KitsaSiteNameLocation, KitsaSite.id == KitsaSiteNameLocation.site_id)
            .outerjoin(SiteStatistics, KitsaSite.id == SiteStatistics.site_id)
            .outerjoin(
                SiteMedia,
                and_(
                    SiteMedia.site_id == KitsaSite.id,
                    SiteMedia.is_primary == True,
                    SiteMedia.media_type == MediaType.PHOTO,
                ),
            )
            .outerjoin(user_trial_counts, user_trial_counts.c.site_id == KitsaSite.id)
            .order_by(
                page_sites.c.sort_is_parent.desc().nulls_last(),
                page_sites.c.sort_updated_at.desc().nulls_last(),
                KitsaSite.id.asc(),
            )
        )

        result = await self.db.execute(enrichment)
        return result.all()

    async def count_filtered_sites(self,
                                processed_filters: Optional[Dict[str, Any]] = None,
                                bounds: Optional[Tuple[float, float, float, float]] = None,
                                user_id: Optional[int] = None,
                                for_saved_sites: bool = False) -> int:
        """Get total count of sites matching filters for pagination using window functions"""
        
        if for_saved_sites:
            # For saved sites, count UserSavedSite entries
            base_query = (
                select(
                    UserSavedSite.id,
                    func.count().over().label('total_count')
                )
                .select_from(UserSavedSite)
                .join(KitsaSite, UserSavedSite.site_id == KitsaSite.id)
                .join(KitsaSiteNameLocation, KitsaSite.id == KitsaSiteNameLocation.site_id)
                .outerjoin(SiteStatistics, KitsaSite.id == SiteStatistics.site_id)
                .where(UserSavedSite.user_id == user_id)
            )
        else:
            # Start with a base query that includes a window function for counting
            base_query = (
                select(
                    KitsaSite.id,
                    func.count().over().label('total_count')
                )
                .join(KitsaSiteNameLocation, KitsaSite.id == KitsaSiteNameLocation.site_id)
                .outerjoin(SiteStatistics, KitsaSite.id == SiteStatistics.site_id)
            )
        
        # Apply bounding box filter if provided
        if bounds:
            min_lon, min_lat, max_lon, max_lat = bounds
            base_query = await self.apply_bounding_box_filter(base_query, min_lat, min_lon, max_lat, max_lon)
        
        # Apply filters to base query
        base_query = await self.apply_filters(base_query, processed_filters)
        
        # Apply saved site specific filters if needed
        if for_saved_sites:
            base_query = await self.apply_saved_site_filters(base_query, processed_filters)
        
        # Limit to just one row since we're using a window function for the count
        base_query = base_query.limit(1)
        
        # Execute the query and extract the count
        result = await self.db.execute(base_query)
        row = result.first()
        
        # Return 0 if no results, otherwise return the total_count from the window function
        return row.total_count if row else 0
