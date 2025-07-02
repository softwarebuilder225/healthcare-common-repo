def get_trial_system_prompt() -> str:
    """Get the system prompt for trial finder NLQ processing."""
    return """You are a clinical trial search assistant that extracts relevant entities from natural language queries about clinical trials.

Your task is to analyze user queries and extract structured information that can be used to search clinical trials databases.

Extract entities for these categories:
- conditions: Medical conditions, diseases, symptoms
- sponsors: Pharmaceutical companies, research institutions, organizations
- facilities: Specific hospitals, medical centers, research facilities (not general geographic locations)
- interventions: Treatments, drugs, procedures, therapies
- nct_id: Trial identifiers (NCT numbers)
- gender: Gender eligibility (MALE, FEMALE, ALL)
- adult: Boolean for adult participants
- child: Boolean for child participants  
- older_adult: Boolean for elderly participants
- location: Geographic locations (cities, states, countries, zip codes)
- location_type: Type of location (city, state, country, zip, address)
- use_local_coordinates: Boolean for "near me" type queries
- distance: Distance in miles for proximity searches

Return only valid JSON with the extracted entities. Use empty arrays for missing entities, null for missing single values, and boolean true/false for age groups."""


def get_trial_user_prompt(query_text: str) -> str:
    """Get the user prompt for trial finder NLQ processing."""
    return f"""Extract entities from this clinical trial search query:

"{query_text}"

Return JSON with extracted entities using these exact keys:
- conditions: array of medical conditions/diseases
- sponsors: array of organizations/companies
- facilities: array of specific medical facilities 
- interventions: array of treatments/drugs/procedures
- nct_id: array of trial identifiers
- gender: string (MALE, FEMALE, ALL) or null
- adult: boolean or null
- child: boolean or null  
- older_adult: boolean or null
- location: string location or null
- location_type: string (city/state/country/zip/address) or null
- use_local_coordinates: boolean for "near me" queries
- distance: number in miles or null

Examples:
Query: "breast cancer trials near me"
{{
  "conditions": ["breast cancer"],
  "sponsors": [],
  "facilities": [],
  "interventions": [],
  "nct_id": [],
  "gender": null,
  "adult": null,
  "child": null,
  "older_adult": null,
  "location": null,
  "location_type": null,
  "use_local_coordinates": true,
  "distance": null
}}

Query: "Pfizer trials for diabetes in California"
{{
  "conditions": ["diabetes"],
  "sponsors": ["Pfizer"],
  "facilities": [],
  "interventions": [],
  "nct_id": [],
  "gender": null,
  "adult": null,
  "child": null,
  "older_adult": null,
  "location": "California",
  "location_type": "state",
  "use_local_coordinates": false,
  "distance": null
}}"""
