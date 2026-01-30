#!/usr/bin/env python3
"""
Enhanced Attio Library
Generic version with batch operations, error handling, validation, and enrichment
"""

import asyncio
import json
import time
import aiohttp
import logging
from typing import Dict, List, Any, Optional
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type
import re

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class EnhancedAttioClient:
    def __init__(self, api_key: str):
        self.api_key = api_key
        self.base_url = "https://api.attio.com/v2"
        self.headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json"
        }
        self.session = None

    async def __aenter__(self):
        self.session = aiohttp.ClientSession(headers=self.headers)
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        if self.session:
            await self.session.close()

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=4, max=10),
        retry=retry_if_exception_type(aiohttp.ClientResponseError),
        reraise=True
    )
    async def _make_request(self, method: str, endpoint: str, data: Optional[Dict] = None):
        """Make an authenticated request to Attio API with retry logic."""
        url = f"{self.base_url}{endpoint}"
        
        try:
            if method.upper() == "GET":
                async with self.session.get(url) as response:
                    if response.status == 429:  # Rate limit
                        logger.warning("Rate limit hit, waiting before retry...")
                        retry_after = int(response.headers.get("Retry-After", 1))
                        await asyncio.sleep(retry_after)
                        raise aiohttp.ClientResponseError(response.request_info, response.history, status=429)
                    
                    response.raise_for_status()
                    return await response.json()
            
            elif method.upper() in ["POST", "PUT", "PATCH"]:
                async with self.session.request(method.upper(), url, json=data) as response:
                    if response.status == 429:  # Rate limit
                        logger.warning("Rate limit hit, waiting before retry...")
                        retry_after = int(response.headers.get("Retry-After", 1))
                        await asyncio.sleep(retry_after)
                        raise aiohttp.ClientResponseError(response.request_info, response.history, status=429)
                    
                    # Capture response text before raising for better error messages
                    if response.status >= 400:
                        error_text = await response.text()
                        logger.error(f"Error response: {error_text}")
                        
                        # Create custom error with full details in the message
                        error = aiohttp.ClientResponseError(
                            request_info=response.request_info,
                            history=response.history,
                            status=response.status,
                            message=f"{response.reason} | {error_text}"
                        )
                        # Store error text as attribute for easier checking
                        error.error_body = error_text
                        raise error
                    
                    response.raise_for_status()
                    return await response.json()
        
        except aiohttp.ClientResponseError as e:
            if e.status == 429:
                # Re-raise to trigger retry
                raise
            else:
                logger.error(f"Request failed: {e.status}, message='{e.message}', url='{e.request_info.url}'")
                raise

    async def batch_create_records(self, object_type: str, records: List[Dict], chunk_size: int = 50):
        """
        Create multiple records with chunked processing and error isolation.
        """
        results = {
            "added": 0,
            "errors": [],
            "total_processed": 0
        }
        
        # Split records into chunks
        for i in range(0, len(records), chunk_size):
            chunk = records[i:i + chunk_size]
            logger.info(f"Processing chunk {i//chunk_size + 1}/{(len(records)-1)//chunk_size + 1}")
            
            for record in chunk:
                try:
                    # Validate record before attempting to create
                    validation_errors = self.validate_record(record)
                    if validation_errors:
                        results["errors"].append({
                            "record": record.get("name", "Unknown"),
                            "error": f"Validation errors: {validation_errors}"
                        })
                        continue
                    
                    # Create the record
                    response = await self._make_request(
                        "POST",
                        f"/objects/{object_type}/records",
                        {"data": {"values": record}}
                    )
                    
                    results["added"] += 1
                    results["total_processed"] += 1
                    
                    # Small delay to avoid hitting rate limits
                    await asyncio.sleep(0.1)
                    
                except Exception as e:
                    results["errors"].append({
                        "record": record.get("name", "Unknown"),
                        "error": str(e)
                    })
                    logger.error(f"Failed to create record: {e}")
                    continue  # Continue with next record
        
        return results

    def validate_record(self, record: Dict[str, Any]) -> List[str]:
        """
        Validate a record against common rules.
        """
        errors = []
        
        # Validate email format if present
        if "email" in record:
            email_pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
            if not re.match(email_pattern, record["email"]):
                errors.append(f"Invalid email format: {record['email']}")
        
        # Check for required fields based on object type
        # This is a simplified validation - in a real implementation, 
        # you'd have more sophisticated validation rules
        if "name" not in record and "primary_email_address" not in record:
            errors.append("Either name or primary_email_address is required")
        
        # Validate data types
        for key, value in record.items():
            if key.endswith("_date") and value:
                # Simple date validation
                if not isinstance(value, str) or not re.match(r'^\d{4}-\d{2}-\d{2}$', value):
                    errors.append(f"Invalid date format for {key}: {value}")
        
        return errors

    async def validate_crm_data(self, data: List[Dict], rules: Optional[Dict] = None):
        """
        Validate CRM data against defined rules.
        """
        validation_results = {
            "valid_records": [],
            "invalid_records": [],
            "validation_errors": []
        }
        
        for i, record in enumerate(data):
            errors = self.validate_record(record)
            
            if errors:
                validation_results["invalid_records"].append({
                    "index": i,
                    "record": record,
                    "errors": errors
                })
                validation_results["validation_errors"].extend(errors)
            else:
                validation_results["valid_records"].append(record)
        
        return validation_results

    async def enrich_contact_data(self, contact_id: str, sources: Optional[List[str]] = None):
        """
        Enrich contact data with information from external sources.
        """
        if not sources:
            sources = ["public_apis", "social_profiles", "company_databases"]
        
        enriched_data = {
            "contact_id": contact_id,
            "enrichment_sources": sources,
            "enriched_fields": {},
            "timestamp": time.time()
        }
        
        # Simulate enrichment process
        # In a real implementation, this would call external APIs
        for source in sources:
            if source == "public_apis":
                # Simulate getting additional data from public APIs
                enriched_data["enriched_fields"]["social_media"] = {
                    "twitter_followers": 1500,
                    "linkedin_connections": 500
                }
            elif source == "company_databases":
                # Simulate getting company data
                enriched_data["enriched_fields"]["company_info"] = {
                    "industry": "Technology",
                    "size": "51-200 employees",
                    "founded": "2015"
                }
        
        return enriched_data

    async def manage_attio_tasks(self, operation: str, task_config: Dict[str, Any]):
        """
        Manage long-running Attio tasks.
        """
        if operation == "create":
            # Simulate creating a task
            task_id = f"task_{int(time.time())}_{hash(json.dumps(task_config)) % 10000}"
            return {
                "task_id": task_id,
                "status": "created",
                "config": task_config,
                "created_at": time.time()
            }
        elif operation == "status":
            # Simulate checking task status
            return {
                "task_id": task_config.get("task_id"),
                "status": "completed",  # Could be 'running', 'failed', 'completed'
                "progress": 100,
                "completed_at": time.time()
            }
        elif operation == "results":
            # Simulate retrieving task results
            return {
                "task_id": task_config.get("task_id"),
                "results": {"processed_count": 1000, "success_count": 980, "error_count": 20},
                "completed_at": time.time()
            }
        elif operation == "cancel":
            return {
                "task_id": task_config.get("task_id"),
                "status": "cancelled"
            }
        else:
            raise ValueError(f"Unsupported operation: {operation}")


# Example usage functions
async def example_batch_import():
    """Example of using batch import functionality."""
    # Sample data for import
    sample_companies = [
        {"name": {"value": "Game Studio Alpha"}, "primary_email_domain": {"value": "alpha-studio.com"}},
        {"name": {"value": "Interactive Games Inc"}, "primary_email_domain": {"value": "igames.com"}},
        {"name": {"value": "Pixel Perfect Studios"}, "primary_email_domain": {"value": "pixel-perfect.com"}},
    ]
    
    # Initialize client (would use real API key in production)
    async with EnhancedAttioClient("fake-api-key") as client:
        results = await client.batch_create_records("companies", sample_companies, chunk_size=2)
        print(f"Batch import results: {results}")


async def example_validation():
    """Example of using validation functionality."""
    sample_data = [
        {"name": {"value": "Valid Company"}, "primary_email_domain": {"value": "valid.com"}},
        {"name": {"value": "Invalid Email"}, "primary_email_domain": {"value": "invalid"}},  # Invalid domain
        {"primary_email_domain": {"value": "no-name.com"}},  # Missing required name
    ]
    
    async with EnhancedAttioClient("fake-api-key") as client:
        validation_results = await client.validate_crm_data(sample_data)
        print(f"Validation results: {validation_results}")


async def example_enrichment():
    """Example of using enrichment functionality."""
    async with EnhancedAttioClient("fake-api-key") as client:
        enriched_data = await client.enrich_contact_data("contact-123", ["public_apis", "company_databases"])
        print(f"Enriched data: {enriched_data}")


if __name__ == "__main__":
    # Run examples
    print("Running Enhanced Attio Examples...")
    
    print("\n1. Batch Import Example:")
    asyncio.run(example_batch_import())
    
    print("\n2. Validation Example:")
    asyncio.run(example_validation())
    
    print("\n3. Enrichment Example:")
    asyncio.run(example_enrichment())
    
    print("\nAll examples completed!")