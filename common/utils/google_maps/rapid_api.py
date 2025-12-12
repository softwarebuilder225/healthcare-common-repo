import requests
import json
import re
from typing import Dict, Optional
import time
from urllib.parse import urlparse


class RapidAPIDetailsFetcher:
    def __init__(self, search_url, business_detail_url, business_photos_url, api_key, host):
        """
        Initialize the RapidAPI Details Fetcher
        """
        self.api_key = api_key
        self.host = host
        self.search_url = search_url
        self.business_detail_url = business_detail_url
        self.business_photos_url = business_photos_url

        self.headers = {
            "X-RapidAPI-Key": self.api_key,
            "X-RapidAPI-Host": self.host
        }
    
    def get_location_business_data(
            self,
            query_string: dict,
            use_business_id: bool = False,
            get_photos: bool = False
    ) -> dict:
        """
        Search and Fetch location details from RapidAPI
        
        Args:
            query_string: Dictionary containing query parameters
        
        Returns:
            dict: Location details or error message
        """
        
        try:
            if use_business_id:
                url = self.business_detail_url
            else:
                url = self.search_url

                
            # Make the API request
            response = requests.get(
                url,
                headers=self.headers,
                params=query_string,
                timeout=30
            )
            
            # Check if request was successful
            response.raise_for_status()
            
            # Parse and return JSON response
            data = response.json()

            if get_photos:
                business_id = data.get("parameters", {}).get("business_id")

                photos_response = self.get_business_photos(business_id)
                photos = photos_response.get('data', {}).get('data', [])
                if photos is not None:  
                    # Add photo data into main data's 'photos_sample' key
                    data.get('data')[0].get('photos_sample', []).extend(photos) 

                    # Remove duplicate photos based on photo_id
                    all_photos = data.get('data')[0].get('photos_sample', [])
                    
                    unique_photos = self.delete_same_photos(all_photos)
                    data['data'][0]['photos_sample'] = unique_photos

            return {
                "success": True,
                "data": data,
                "status_code": response.status_code
            }
            
        except requests.exceptions.HTTPError as http_err:
            return {
                "success": False,
                "error": f"HTTP error occurred: {http_err}",
                "status_code": response.status_code if response else None,
                "response_text": response.text if response else None
            }
        except requests.exceptions.ConnectionError as conn_err:
            return {
                "success": False,
                "error": f"Connection error occurred: {conn_err}"
            }
        except requests.exceptions.Timeout as timeout_err:
            return {
                "success": False,
                "error": f"Timeout error occurred: {timeout_err}"
            }
        except requests.exceptions.RequestException as req_err:
            return {
                "success": False,
                "error": f"An error occurred: {req_err}"
            }
        except json.JSONDecodeError as json_err:
            return {
                "success": False,
                "error": f"JSON decode error: {json_err}",
                "response_text": response.text if response else None
            }
        except Exception as e:
            return {
                "success": False,
                "error": f"An unexpected error occurred: {e}"
            }
    

    def get_business_photos(self, business_id: str) -> dict:
        try:

            url = self.business_photos_url
            query_string = {
                "business_id": business_id,
                "limit": 10
            }
            response = requests.get(
                url,
                headers=self.headers,
                params=query_string,
                timeout=30
            )
            
            # Check if request was successful
            response.raise_for_status()
            
            # Parse and return JSON response
            data = response.json()

            return {
                "success": True,
                "data": data,
                "status_code": response.status_code
            } 
        except Exception as e:
            return {
               "success": False,
                "error": f"An unexpected error occurred: {e}"
            }



    def delete_same_photos(self, photos: list) -> list:
        """
        Remove duplicate photos from a list based on photo_id.
        
        Args:
            photos: List of photo dictionaries containing photo_id
            
        Returns:
            List of unique photos (duplicates removed)
        """
        if not photos:
            return []
        
        seen_photo_ids = set()
        unique_photos = []
        
        for photo in photos:
            photo_id = photo.get('photo_id')
            
            # If photo_id exists and hasn't been seen before, add it
            if photo_id and photo_id not in seen_photo_ids:
                seen_photo_ids.add(photo_id)
                unique_photos.append(photo)
        
        return unique_photos

    def resolve_shortened_url(self, short_url: str) -> str:
        """
        Resolve a shortened Google Maps URL to get the full URL.
        
        Args:
            short_url: Shortened Google Maps URL
            
        Returns:
            Full Google Maps URL
        """
        try:
            response = requests.head(short_url, allow_redirects=True, timeout=10)
            if response.status_code >= 400 or response.url == short_url:
                response = requests.get(short_url, allow_redirects=True, timeout=10)
            
            return response.url
        except Exception as e:
            print(f"Error resolving URL: {e}")
            return None    
    
    def extract_place_name_from_url(self, url: str) -> Optional[str]:
        """
        Extract place name from Google Maps URL.

        Args:
            url: Google Maps URL
            
        Returns:
            Place name if found
        """
        # Pattern for place name in URL
        pattern = r'/place/([^/]+)'
        match = re.search(pattern, url)
        
        if match:
            place_name = match.group(1).replace('+', ' ')
            # Decode URL encoding
            import urllib.parse
            return urllib.parse.unquote(place_name)
        
        return None
    
    def extract_coordinates(self, url: str) -> Optional[tuple]:
        """
        Extract latitude and longitude from Google Maps URL.
        
        Args:
            url: Google Maps URL
            
        Returns:
            Tuple of (latitude, longitude) if found
        """
        # Pattern for coordinates in URL
        coord_pattern = r'@(-?\d+\.\d+),(-?\d+\.\d+)'
        match = re.search(coord_pattern, url)
        
        if match:
            return (float(match.group(1)), float(match.group(2)))
        
        return None
    
    def extract_business_id_from_url(self, url: str) -> Optional[str]:
        """
        Extract business ID from Google Maps URL.

        Args:
            url: Google Maps URL
            
        Returns:
            Business ID if found
        """
        # Pattern for business ID in URL
        pattern = r'0x[0-9a-fA-F]+:0x[0-9a-fA-F]+'
        match = re.findall(pattern, url)

        business_ids = match if match else []
        return business_ids

    def get_maps_url_type(self, url: str) -> str:
        parsed = urlparse(url)
        host = parsed.netloc.lower()

        if "maps.app.goo.gl" in host:
            return "short"
        elif "google.com" in host and "/maps/place" in parsed.path:
            return "expanded"
        else:
            return "unknown"


if __name__ == "__main__":
    # Your RapidAPI key
    search_url = "https://local-business-data.p.rapidapi.com/search"
    business_detail_url = "https://local-business-data.p.rapidapi.com/business-details"
    api_key = "<YOUR_RAPIDAPI_KEY>"
    host = "local-business-data.p.rapidapi.com"
    
    # Initialize the fetcher
    fetcher = RapidAPIDetailsFetcher(search_url, business_detail_url, api_key, host)

    # Example usage
    site_name = "Posh Boutique"
    city = "Bloomington"
    state = "Indiana"
    
    print(f"Searching for: {site_name}, {city}, {state}")
    print("-" * 50)
    
    query_params = {
        "query": f'{site_name}, {city}, {state}',
        "limit": 1,
        "language": "en",
        "region": 'us',
        "extract_emails_and_contacts": 'true'
        
    }

    result = fetcher.get_location_business_data(query_params, use_business_id=False)

    print("-" * 50)
    print("Results: {}".format(result))
    print("-" * 50)