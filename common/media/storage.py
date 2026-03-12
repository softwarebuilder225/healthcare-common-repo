"""
S3 storage utilities for media uploads.
"""
import logging
from dataclasses import dataclass
from datetime import datetime
from typing import List, Optional, Dict
import boto3
from botocore.exceptions import ClientError

from common.utils.config_settings import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()


@dataclass
class MediaUploadResult:
    """Result of a media upload operation"""
    cloudfront_path: str
    s3_key: str
    file_size: int
    mime_type: str
    width: Optional[int] = None
    height: Optional[int] = None
    variant_name: Optional[str] = None


class S3MediaStorage:
    """
    Base class for S3 operations on media files.
    Subclass this to specify which bucket to use.
    """
    
    def __init__(self, bucket: str):
        """
        Initialize S3 storage with specified bucket.
        
        Args:
            bucket: S3 bucket name to use for all operations
        """
        self.s3_client = boto3.client('s3')
        self.bucket = bucket
    
    def upload(
        self,
        file_data: bytes,
        s3_key: str,
        content_type: str = "image/webp",
        metadata: Optional[Dict[str, str]] = None
    ) -> bool:
        """
        Upload file to S3.
        
        Args:
            file_data: File content bytes
            s3_key: S3 object key
            content_type: MIME type
            metadata: Optional metadata dict
            
        Returns:
            True if successful, False otherwise
        """
        try:
            upload_metadata = metadata or {}
            upload_metadata["uploaded_at"] = datetime.utcnow().isoformat()
            
            self.s3_client.put_object(
                Bucket=self.bucket,
                Key=s3_key,
                Body=file_data,
                ContentType=content_type,
                Metadata=upload_metadata
            )
            return True
        except ClientError as e:
            logger.error(f"Error uploading to S3: {str(e)}")
            return False
    
    def list_objects(self, prefix: str) -> List[str]:
        """
        List all objects with given prefix.

        Paginates through all results — S3 returns at most 1000 keys per call,
        so this method follows NextContinuationToken until exhausted.
        
        Args:
            prefix: S3 key prefix
            
        Returns:
            List of object keys
        """
        try:
            logger.info(f"Listing objects in bucket={self.bucket}, prefix={prefix}")

            objects = []
            kwargs = {"Bucket": self.bucket, "Prefix": prefix}

            while True:
                response = self.s3_client.list_objects_v2(**kwargs)
                if 'Contents' in response:
                    objects.extend(obj['Key'] for obj in response['Contents'])

                if response.get('IsTruncated'):
                    kwargs['ContinuationToken'] = response['NextContinuationToken']
                else:
                    break

            logger.info(f"Found {len(objects)} existing objects")
            return objects
            
        except ClientError as e:
            logger.error(f"Error listing S3 objects: {str(e)}")
            return []
        except Exception as e:
            logger.error(f"Unexpected error listing S3 objects: {str(e)}")
            return []
    
    def delete_objects(self, object_keys: List[str]) -> bool:
        """
        Delete multiple S3 objects.
        
        Args:
            object_keys: List of S3 object keys to delete
            
        Returns:
            True if successful, False otherwise
        """
        if not object_keys:
            logger.info("No objects to delete")
            return True
        
        try:
            logger.info(f"Deleting {len(object_keys)} objects from S3")
            
            # S3 batch delete requires this format
            objects_to_delete = [{'Key': key} for key in object_keys]
            
            response = self.s3_client.delete_objects(
                Bucket=self.bucket,
                Delete={'Objects': objects_to_delete}
            )
            
            deleted = len(response.get('Deleted', []))
            errors = response.get('Errors', [])
            
            if errors:
                logger.error(f"Errors deleting objects: {errors}")
                return False
            
            logger.info(f"Successfully deleted {deleted} objects")
            return True
            
        except ClientError as e:
            logger.error(f"Error deleting S3 objects: {str(e)}")
            return False
        except Exception as e:
            logger.error(f"Unexpected error deleting S3 objects: {str(e)}")
            return False
    
    def cleanup_prefix(self, prefix: str) -> bool:
        """
        Delete all objects with given prefix.
        
        Args:
            prefix: S3 key prefix
            
        Returns:
            True if successful
        """
        objects = self.list_objects(prefix)
        return self.delete_objects(objects)

    def exists(self, s3_key: str) -> bool:
        """Check whether a key exists in S3 without downloading the object."""
        try:
            self.s3_client.head_object(Bucket=self.bucket, Key=s3_key)
            return True
        except ClientError as e:
            if e.response['Error']['Code'] in ('404', 'NoSuchKey'):
                return False
            logger.error(f"Error checking S3 key existence for {s3_key}: {str(e)}")
            return False
        
    def download(self, s3_key: str) -> Optional[bytes]:
        """Download file from S3"""
        try:
            response = self.s3_client.get_object(
                Bucket=self.bucket,
                Key=s3_key
            )
            return response['Body'].read()
        except ClientError as e:
            logger.error(f"Error downloading from S3: {str(e)}")
            return None


class DataStoreBucketStorage(S3MediaStorage):
    """
    S3 storage for DATASTORE_BUCKET.
    Use this for all user-uploaded media (photos, videos, posts, profiles, etc.).
    """
    
    def __init__(self):
        super().__init__(bucket=settings.DATASTORE_BUCKET)


class MediaBucketS3Storage(S3MediaStorage):
    """
    S3 storage for MEDIALIBRARY_BUCKET.
    Use this for document library and shared media resources.
    """
    
    def __init__(self):
        super().__init__(bucket=settings.MEDIALIBRARY_BUCKET)