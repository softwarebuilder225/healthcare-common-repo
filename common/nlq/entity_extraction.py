import json
import logging
from typing import Dict, List, Any, Optional
import os
from datetime import datetime, timezone, timedelta

from common.utils.utils_llm import LLMClient
from sqlalchemy import select, update

from common.nlq.prompt_nlq_sites            import get_system_prompt, get_user_prompt
from common.nlq.prompt_nlq_trials           import get_trial_system_prompt, get_trial_user_prompt
from common.sqlalchemy_models.user.query    import NLQ


# Configure logging
logger = logging.getLogger(__name__)

class LLMEntityExtractor:
    """Helper class for extracting entities from natural language queries using various LLMs."""
    
    def __init__(self, model_name: Optional[str] = None, search_context: str = "site_search"):
        # Get model from param or environment, with a fallback default
        # NOTE: do we need to use WEBSITE_MAP_NLQ_LLM_MODEL model yet or claude 4.6?
        # self.model_name = model_name or os.environ.get("WEBSITE_MAP_NLQ_LLM_MODEL", "bedrock/us.anthropic.claude-sonnet-4-6")
        self.model_name = model_name or "bedrock/us.anthropic.claude-sonnet-4-6"
        self.search_context = search_context
        self._client = LLMClient(model_name=self.model_name, temperature=0, max_tokens=2000)
        logger.info(f"Initialized LLMEntityExtractor with model: {self.model_name}, context: {search_context}")
    
    async def extract_entities(self, nlq_text: str) -> Dict[str, List[str]]:

        logger.info(f"Extracting entities from NLQ using model {self.model_name}: {nlq_text}")
        
        try:
            # Choose the appropriate prompts based on search context
            if self.search_context == "trial_search":
                system_prompt = get_trial_system_prompt()
                user_message = get_trial_user_prompt(nlq_text)
            else:
                # Default to site search prompts
                system_prompt = get_system_prompt()
                user_message = get_user_prompt(nlq_text)
            
            content = await self._client.async_generate_response(
                prompt=user_message,
                system_prompt=system_prompt,
            )
            
            # Parse the JSON response
            try:
                extracted = json.loads(content)
                print(f"********** Extracted Entities ({self.search_context}) **********")
                print(extracted)
                print("**********  **********")
                
                # Return the extracted entities as-is for trial search
                # For backward compatibility with site search, ensure we have the expected keys
                if self.search_context == "trial_search":
                    # Ensure we have the expected structure for trial search
                    result = {
                        "conditions": extracted.get("conditions", []),
                        "sponsors": extracted.get("sponsors", []),
                        "facilities": extracted.get("facilities", []),
                        "interventions": extracted.get("interventions", []),
                        "nct_id": extracted.get("nct_id", []),
                        "gender": extracted.get("gender", None),
                        "adult": extracted.get("adult", None),
                        "child": extracted.get("child", None),
                        "older_adult": extracted.get("older_adult", None),
                        "location": extracted.get("location", None),
                        "location_type": extracted.get("location_type", None),
                        "use_local_coordinates": extracted.get("use_local_coordinates", False),
                        "distance": extracted.get("distance", None)
                    }
                    logger.info(f"Successfully extracted trial entities: {result}")
                    return result
                else:
                    # Site search format
                    result = {
                        "conditions": extracted.get("conditions", []),
                        "sponsors": extracted.get("sponsors", []),
                        # Add location entities
                        "city": extracted.get("city", None),
                        "state": extracted.get("state", None),
                        "zip": extracted.get("zip", None),
                        "country": extracted.get("country", None)
                    }
                    logger.info(f"Successfully extracted entities: {result}")
                    return result
                
            except json.JSONDecodeError:
                logger.warning(f"Failed to parse LLM response as JSON: {content}")
                # If JSON parsing fails, try to extract entities using fallback method
                return self._fallback_extraction(content)
                
        except Exception as e:
            logger.error(f"Error extracting entities from NLQ with {self.model_name}: {str(e)}", exc_info=True)
            # Return empty results on error
            if self.search_context == "trial_search":
                return {
                    "conditions": [], 
                    "sponsors": [],
                    "facilities": [],
                    "interventions": [],
                    "nct_id": [],
                    "gender": None,
                    "adult": None,
                    "child": None,
                    "older_adult": None,
                    "location": None,
                    "location_type": None,
                    "use_local_coordinates": False,
                    "distance": None
                }
            else:
                return {"conditions": [], "sponsors": []}
    
    def _fallback_extraction(self, content: str) -> Dict[str, List[str]]:
        """Fallback extraction method if JSON parsing fails."""
        if self.search_context == "trial_search":
            result = {
                "conditions": [], 
                "sponsors": [],
                "facilities": [],
                "interventions": [],
                "nct_id": [],
                "gender": None,
                "adult": None,
                "child": None,
                "older_adult": None,
                "location": None,
                "location_type": None,
                "use_local_coordinates": False,
                "distance": None
            }
        else:
            result = {
                "conditions": [], 
                "sponsors": [],
                "city": None,
                "state": None,
                "zip": None,
                "country": None
            }
        
        # Look for conditions section
        if "conditions" in content.lower():
            conditions_text = content.lower().split("conditions")[1].split("sponsors")[0] if "sponsors" in content.lower() else content.lower().split("conditions")[1]
            # Extract words that might be conditions
            words = [w.strip() for w in conditions_text.replace("[", "").replace("]", "").replace("\"", "").replace("'", "").split(",")]
            result["conditions"] = [w for w in words if w and w not in [":", "-", "none", "n/a"]]
        
        # Look for sponsors section
        if "sponsors" in content.lower():
            sponsors_text = content.lower().split("sponsors")[1]
            # Extract words that might be sponsors
            words = [w.strip() for w in sponsors_text.replace("[", "").replace("]", "").replace("\"", "").replace("'", "").split(",")]
            result["sponsors"] = [w for w in words if w and w not in [":", "-", "none", "n/a"]]
            
        # Extract location entities if present
        if self.search_context != "trial_search":
            location_keys = ["city", "state", "zip", "country"]
            for key in location_keys:
                if key in content.lower():
                    key_text = content.lower().split(key)[1].split("\n")[0]
                    value = key_text.replace(":", "").strip().replace("\"", "").replace("'", "")
                    if value and value.lower() not in ["none", "n/a", "-"]:
                        result[key] = value
            
        logger.info(f"Fallback extraction returned: {result}")
        return result

# Function to create a new extractor with a specific model and context
def create_extractor(model_name: str, search_context: str = "site_search") -> LLMEntityExtractor:
    """Create a new extractor with a specific model and search context"""
    return LLMEntityExtractor(model_name, search_context)

async def get_or_create_nlq_result(db, query_text: str, llm_model: str = "bedrock/us.anthropic.claude-sonnet-4-6", 
                                 search_context: str = "site_search", cache_days: int = 7) -> Dict[str, Any]:
    """
    Get cached NLQ result if it exists, or create a new one using LLM.
    
    Args:
        db: Database session
        query_text: The natural language query text
        llm_model: The LLM model to use
        search_context: Context identifier for this search ("site_search" or "trial_search")
        cache_days: Number of days to cache the result
        
    Returns:
        Dict with extracted entities from cache or fresh LLM call
    """
    # Generate hash for the query
    query_hash      = NLQ.generate_query_hash(query_text)
    normalized_text = NLQ.normalize_query(query_text)
    
    # Get current time
    now = datetime.now(timezone.utc)
    
    # Check if query exists and is not expired
    query = (
        select(NLQ)
        .where(
            NLQ.query_hash == query_hash,
            NLQ.llm_model == llm_model,
            NLQ.search_context == search_context,
            # Check if not expired or expiration is NULL
            (NLQ.expires_at > now) | (NLQ.expires_at.is_(None))
        )
    )
    
    result = await db.execute(query)
    existing_query = result.scalars().first()
    
    if existing_query:
        logger.info(f"Found cached NLQ result for query: {normalized_text[:50]}...")
        
        # Increment the search count
        await db.execute(
            update(NLQ)
            .where(NLQ.id == existing_query.id)
            .values(total_searches = (existing_query.total_searches or 0) + 1)
        )
        await db.commit()
        
        # Return the processed result
        if existing_query.processed_result:
            return existing_query.processed_result
    
    # If not found or expired, extract using LLM
    extractor = LLMEntityExtractor(llm_model, search_context)
    extracted = await extractor.extract_entities(query_text)
    
    # Calculate expiration date
    expires_at = now + timedelta(days=cache_days)
    
    if existing_query:
        # Update the existing query with new results and reset expiration
        await db.execute(
            update(NLQ)
            .where(NLQ.id == existing_query.id)
            .values(
                processed_result=extracted,
                expires_at=expires_at
            )
        )
    else:
        # Create a new query record
        new_query = NLQ(
            normalized_text=normalized_text,
            query_hash=query_hash,
            llm_model=llm_model,
            search_context=search_context,
            processed_result=extracted,
            expires_at=expires_at,
            total_searches=1
        )
        db.add(new_query)
    
    await db.commit()
    return extracted

# Updated function that uses the database cache
async def extract_nlq_entities(nlq_text: str, db=None, model_name: Optional[str] = None, 
                              search_context: str = "site_search", cache_days: int = 7) -> Dict[str, List[str]]:
    """
    Extract entities from NLQ with database caching if db session is provided.
    
    Args:
        nlq_text: The natural language query text
        db: Optional database session for caching
        model_name: LLM model to use
        search_context: Context identifier for this search ("site_search" or "trial_search")
        cache_days: Number of days to cache the result
        
    Returns:
        Dict with extracted entities
    """
    # If model_name not provided, try to get from environment variables
    if not model_name:
        model_name = os.environ.get("WEBSITE_MAP_NLQ_LLM_MODEL", "bedrock/us.anthropic.claude-sonnet-4-6")
    
    # If DB is provided, use caching system
    if db:
        try:
            return await get_or_create_nlq_result(
                db, 
                nlq_text,
                llm_model=model_name,
                search_context=search_context,
                cache_days=cache_days
            )
        except Exception as e:
            logger.error(f"Error with NLQ database caching: {str(e)}", exc_info=True)
            # Fall back to direct extraction if database operations fail
    
    # Direct extraction without caching if no DB or if caching fails
    extractor = LLMEntityExtractor(model_name, search_context)
    return await extractor.extract_entities(nlq_text)