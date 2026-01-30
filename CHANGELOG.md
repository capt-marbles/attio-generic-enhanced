# Attio Generic Enhanced - Changelog

## 2026-01-30 - Critical Bug Fix + Error Handling

### 🐛 Critical Bug Fix

**Fixed PATCH/PUT requests:**
- **Bug:** All POST/PUT/PATCH requests were incorrectly using `session.post()` 
- **Fix:** Now correctly uses `session.request(method, ...)` to honor the HTTP method
- **Impact:** PATCH requests now work properly (previously returned 404 errors)

```python
# Before (WRONG):
async with self.session.post(url, json=data) as response:

# After (CORRECT):
async with self.session.request(method.upper(), url, json=data) as response:
```

### ✨ Enhanced Error Response Capture

**Improved error handling:**
- Now captures full Attio API error response body when requests fail
- Stores error body in `error.error_body` attribute on exceptions
- Includes error details in exception message for better debugging

**Better error detection:**
- Enables detection of specific error types (e.g., `uniqueness_conflict`)
- Makes it possible to handle duplicate email errors gracefully
- Improves error messages with full API response context

### Technical Details

```python
# Captures error response before raising
if response.status >= 400:
    error_text = await response.text()
    logger.error(f"Error response: {error_text}")
    
    error = aiohttp.ClientResponseError(
        request_info=response.request_info,
        history=response.history,
        status=response.status,
        message=f"{response.reason} | {error_text}"
    )
    error.error_body = error_text  # ← New attribute
    raise error
```

### Benefits

1. **PATCH/PUT now work** - Critical fix for update operations
2. **Better error handling** - Can detect specific error codes (like uniqueness_conflict)
3. **Cleaner scripts** - No need to parse log output to understand failures
4. **Graceful degradation** - Can skip known issues instead of failing
5. **Debugging** - Full API error response available in exceptions

### Compatibility

The bug fix is **backward compatible** in the sense that code that was working will continue to work. However, code that was **failing due to the PATCH bug will now work correctly**.

The new `error_body` attribute is optional and only used when needed for advanced error handling.
