# Enhanced Attio CRM - Generic Version

Advanced Attio CRM integration with enhanced functionality for general-purpose CRM operations.

## Features

### 1. Batch Operations for Bulk Imports
- Process large volumes of records efficiently
- Configurable chunk sizes to avoid rate limits
- Progress tracking during bulk operations
- Error isolation - failed records don't stop the entire batch
- Detailed failure reporting

### 2. Enhanced Error Handling with Retry Logic
- Automatic retry on rate limits with exponential backoff
- Connection failure handling with retry mechanism
- Comprehensive exception handling for different error types
- Proper logging of retry attempts and failures

### 3. Data Validation for CRM Scenarios
- Type-specific validation (person, organization, deal, etc.)
- Email format validation with regex patterns
- Required field validation with customizable rules
- Data type validation for numeric fields
- Custom validation rules per record type

### 4. General-Purpose Enrichment Functions
- Contact data enrichment from multiple sources
- Company data lookup and augmentation
- Social media profile integration
- Industry and size data enhancement
- Domain extraction from email addresses

### 5. Robust Task Management Features
- Task lifecycle management (start, run, complete, fail)
- Task status tracking with timestamps
- Result persistence and retrieval
- Task metadata storage with parameters
- Comprehensive logging of task operations

## Installation

1. Ensure you have Python 3.7+ installed
2. Install dependencies:
   ```bash
   pip install aiohttp tenacity
   ```
3. Set up your Attio API key:
   ```bash
   echo "ATTIO_API_KEY=your_actual_api_key" >> ~/.env
   ```

## Usage Examples

### Batch Import
```python
from enhanced_attio_lib import EnhancedAttioClient
import asyncio

async def batch_import_example():
    async with EnhancedAttioClient("your_api_key") as client:
        sample_records = [
            {"name": {"value": "Company 1"}, "primary_email_domain": {"value": "company1.com"}},
            {"name": {"value": "Company 2"}, "primary_email_domain": {"value": "company2.com"}},
        ]
        
        results = await client.batch_create_records("companies", sample_records, chunk_size=10)
        print(results)

asyncio.run(batch_import_example())
```

### Data Validation
```python
async def validation_example():
    sample_data = [
        {"name": {"value": "Valid Company"}, "primary_email_domain": {"value": "valid.com"}},
        {"name": {"value": "Invalid Email"}, "primary_email_domain": {"value": "invalid"}},  # Invalid domain
    ]
    
    async with EnhancedAttioClient("your_api_key") as client:
        validation_results = await client.validate_crm_data(sample_data)
        print(validation_results)

asyncio.run(validation_example())
```

### Contact Enrichment
```python
async def enrichment_example():
    async with EnhancedAttioClient("your_api_key") as client:
        enriched_data = await client.enrich_contact_data("contact-123", ["public_apis", "company_databases"])
        print(enriched_data)

asyncio.run(enrichment_example())
```

## Configuration

The skill can be configured via the `config.json` file to adjust:
- Default batch chunk sizes
- Retry attempt limits
- Validation rules
- Enabled features

## Security

- API keys are handled securely via environment variables
- No hardcoded credentials in the code
- All API calls use proper authentication headers
- Connection pooling for secure session management

## Performance

- Async/await support for concurrent operations
- Connection pooling with session reuse
- Efficient memory usage during batch processing
- Optimized API calls with proper resource management