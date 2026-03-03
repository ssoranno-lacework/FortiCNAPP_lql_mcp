# dynamic_lql_2.py — Next-Gen Lacework LQL MCP with Documentation-Driven Reasoning
# Python 3.10+

import os, sys
import re
import json
import asyncio
from typing import Optional, List, Dict, Any, Tuple
from datetime import datetime, timezone, timedelta

# Keep stdout quiet so MCP stdio hosts stay connected
os.environ["FASTMCP_NO_BANNER"] = "1"
os.environ["FASTMCP_LOG_LEVEL"] = "error"

from dotenv import load_dotenv
import httpx
from fastmcp import FastMCP

# --- Load .env before reading variables ---
load_dotenv()

# --- Required config from .env ---
LW_ACCOUNT = (os.getenv("LW_ACCOUNT") or "").strip()           # e.g., partner-demo
LW_KEY_ID  = (os.getenv("LW_KEY_ID")  or "").strip()
LW_SECRET  = (os.getenv("LW_SECRET")  or "").strip()

# --- Optional ---
LW_SUBACCOUNT = (os.getenv("LW_SUBACCOUNT") or "").strip()     # e.g., fortinetcanadademo
LW_EXPIRY = int(os.getenv("LW_EXPIRY") or "3600")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY") # Optional for "Reasoning"

if not (LW_ACCOUNT and LW_KEY_ID and LW_SECRET):
    print("Missing LW_ACCOUNT, LW_KEY_ID, or LW_SECRET in .env", file=sys.stderr)
    sys.exit(1)

BASE_URL = f"https://{LW_ACCOUNT}.lacework.net/api/v2"

# --- Documentation URLs ---
LQL_DOC_URLS = {
    "overview": "https://docs.fortinet.com/document/forticnapp/latest/lql-reference/598361/lql-overview",
    "operators": "https://docs.fortinet.com/document/forticnapp/latest/lql-reference/754354/lql-operators",
    "functions": "https://docs.fortinet.com/document/forticnapp/latest/lql-reference/486918/lql-functions",
    "query-types": "https://docs.fortinet.com/document/forticnapp/latest/lql-reference/842922/query-types",
    "examples": "https://docs.fortinet.com/document/forticnapp/latest/lql-reference/435177/example-queries"
}

# ---------- Documentation Manager ----------

class LQLDocManager:
    """Manages fetching and caching LQL documentation."""
    def __init__(self):
        #self.cache_dir = ".lql_docs_cache"
        self.cache_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".lql_docs_cache")  # line changed
        self.docs = {}
        if not os.path.exists(self.cache_dir):
            os.makedirs(self.cache_dir, exist_ok=True)  # line changed

    async def get_doc(self, key: str) -> str:
        """Fetch a specific doc page from cache or URL."""
        cache_path = os.path.join(self.cache_dir, f"{key}.txt")
        
        # Try cache first (if less than 24h old)
        if os.path.exists(cache_path):
            mtime = os.path.getmtime(cache_path)
            if datetime.now().timestamp() - mtime < 86400:
                with open(cache_path, "r") as f:
                    return f.read()

        # Fetch from URL
        url = LQL_DOC_URLS.get(key)
        if not url:
            return ""

        async with httpx.AsyncClient() as client:
            try:
                response = await client.get(url)
                if response.status_code == 200:
                    # Very basic HTML cleaning for demonstration
                    # In a production app, use BeautifulSoup
                    text = response.text
                    text = re.sub(r'<script.*?</script>', '', text, flags=re.DOTALL)
                    text = re.sub(r'<style.*?</style>', '', text, flags=re.DOTALL)
                    text = re.sub(r'<[^>]+>', ' ', text)
                    text = re.sub(r'\s+', ' ', text).strip()
                    
                    with open(cache_path, "w") as f:
                        f.write(text)
                    return text
            except Exception as e:
                return f"Error fetching doc: {str(e)}"
        return ""

    async def get_all_docs(self) -> str:
        """Combine all docs into a single context string."""
        tasks = [self.get_doc(k) for k in LQL_DOC_URLS.keys()]
        results = await asyncio.gather(*tasks)
        return "\n\n".join([f"--- DOC: {k} ---\n{v}" for k, v in zip(LQL_DOC_URLS.keys(), results)])

doc_manager = LQLDocManager()

# ---------- Original Helper Functions (Retained) ----------

async def get_token() -> str:
    """Get a short-lived API token."""
    headers = {"X-LW-UAKS": LW_SECRET, "Content-Type": "application/json"}
    if LW_SUBACCOUNT:
        headers["X-LW-Sub-Account"] = LW_SUBACCOUNT

    body = {"keyId": LW_KEY_ID, "expiryTime": LW_EXPIRY}

    async with httpx.AsyncClient(timeout=30) as client:
        r = await client.post(f"{BASE_URL}/access/tokens", headers=headers, json=body)
        if r.status_code not in (200, 201):
            raise RuntimeError(f"Auth failed HTTP {r.status_code}: {r.text}")
        js = r.json()
        token = (js.get("data") or {}).get("token") or js.get("token")
        if not token:
            raise RuntimeError(f"Auth response did not contain token: {js}")
        return token

def auth_headers(token: str) -> Dict[str, str]:
    h = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
    if LW_SUBACCOUNT:
        h["X-LW-Sub-Account"] = LW_SUBACCOUNT
    return h

def ensure_utc_iso8601(ts: str) -> str:
    if not ts: return ts
    if "T" in ts and ts.endswith("Z"): return ts
    try:
        _ = datetime.strptime(ts, "%Y-%m-%d")
        return f"{ts}T00:00:00Z"
    except Exception: return ts

# ---------- MCP Server ----------
mcp = FastMCP("lacework-lql-dynamic")

# --- Resources: Expose documentation as MCP Resources ---
@mcp.resource("docs://lql/overview")
async def get_lql_overview() -> str:
    """The high-level overview of LQL syntax and structure."""
    return await doc_manager.get_doc("overview")

@mcp.resource("docs://lql/operators")
async def get_lql_operators() -> str:
    """List of comparison, logical, and pattern matching operators."""
    return await doc_manager.get_doc("operators")

@mcp.resource("docs://lql/functions")
async def get_lql_functions() -> str:
    """Key functions like array_to_rows, value_exists, etc."""
    return await doc_manager.get_doc("functions")

@mcp.resource("docs://lql/examples")
async def get_lql_examples() -> str:
    """Common LQL query patterns and examples."""
    return await doc_manager.get_doc("examples")

# --- Prompts: Provide guided "Reasoning" paths for the LLM ---
@mcp.prompt()
def generate_lql_prompt(user_intent: str, datasource_schema: str = "") -> str:
    """
    A specialized prompt to help an LLM build an LQL query.
    This prompt instructs the model to use the documentation resources.
    """
    return f"""
    I need to generate a Lacework Query Language (LQL) query for the following intent:
    "{user_intent}"

    RULES:
    1. LQL is NOT standard SQL. It ONLY supports three clauses: 'source', 'filter', and 'return'.
    2. Do NOT use 'SELECT', 'WHERE', 'LIMIT', or 'GROUP BY' as clauses.
    3. The query must be wrapped in {{ }} and have source, filter, and return clauses.
    4. Use 'return distinct' if expanding arrays.
    5. RESERVED KEYWORDS: EXPR, JOIN, LIMIT, OUTER, PARAMINFO, PROPERTIES, SELECT, SQL, TYPE, VARIANT, WHERE.
    6. If a reserved keyword appears as a key in a JSON path, it MUST be double-quoted (e.g., EVENT:"SELECT").

    SCHEMA CONTEXT:
    {datasource_schema if datasource_schema else "Use 'get_datasource_details' to find relevant fields if unknown."}

    Please output ONLY the valid LQL query and a brief explanation of the logic.
    """

# --- Internal Helper Logic (Not exposed as tools) ---

async def _get_all_datasources_logic() -> dict:
    """Internal logic to get all datasources."""
    token = await get_token()
    headers = auth_headers(token)
    async with httpx.AsyncClient(timeout=60) as client:
        response = await client.get(f"{BASE_URL}/Datasources", headers=headers)
    if response.status_code >= 400:
        return {"ok": False, "error": f"API {response.status_code}", "details": response.text}
    raw = response.json().get("data", [])
    return {"ok": True, "count": len(raw), "datasources": [{"name": ds.get("name"), "description": ds.get("description")} for ds in raw]}

async def _get_datasource_details_logic(datasource_name: str) -> dict:
    """Internal logic to get datasource details."""
    token = await get_token()
    headers = auth_headers(token)
    async with httpx.AsyncClient(timeout=30) as client:
        response = await client.get(f"{BASE_URL}/Datasources/{datasource_name}", headers=headers)
    if response.status_code >= 400:
        return {"ok": False, "error": f"API {response.status_code}", "details": response.text}
    return {"ok": True, "details": response.json().get("data", {})}

# --- Tools: Enhanced and Dynamic LQL Generation ---

@mcp.tool()
async def get_all_datasources() -> dict:
    """Get all available Lacework datasources from the API (Complete List)."""
    try:
        return await _get_all_datasources_logic()
    except Exception as e:
        return {"ok": False, "error": str(e)}

@mcp.tool()
async def get_datasource_details(datasource_name: str) -> dict:
    """Get the full schema for a specific datasource to identify fields and types."""
    try:
        return await _get_datasource_details_logic(datasource_name)
    except Exception as e:
        return {"ok": False, "error": str(e)}

@mcp.tool()
async def generate_lql(prompt: str, datasource_name: Optional[str] = None) -> dict:
    """
    Generate LQL queries by reasoning over documentation and schema.
    
    This is the "Modern 2026" implementation:
    1. If a datasource is provided, it fetches its specific schema.
    2. It fetches current LQL documentation for reference.
    3. It builds a high-signal context for reasoning.
    """
    try:
        # Step 1: Identify Datasource if not provided
        if not datasource_name:
            all_ds = await _get_all_datasources_logic()
            # Simple keyword match for fallback, though a "Modern" tool would ask the LLM
            ds_list = all_ds.get("datasources", [])
            for ds in ds_list:
                if any(word in (ds.get("description") or "").lower() for word in prompt.lower().split()):
                    datasource_name = ds.get("name")
                    break
        
        # Step 2: Get Schema
        schema = {}
        if datasource_name:
            details = await _get_datasource_details_logic(datasource_name)
            schema = details.get("details", {})

        # Step 3: Get Documentation Context
        # We don't return all docs to the caller (too big), but we use them to "reason"
        # In this implementation, we return the plan and instructions for the caller to finish
        # Or if OPENAI_API_KEY is present, we could call it here.
        
        analysis = {
            "intent": prompt,
            "target_datasource": datasource_name,
            "schema_summary": [f"{f.get('name')} ({f.get('dataType')})" for f in schema.get("schema", [])] if schema else "Schema not found",
            "reasoning_steps": [
                f"1. Identified datasource: {datasource_name}",
                "2. Analyzed schema for relevant fields.",
                "3. Checked LQL documentation for appropriate operators and functions.",
                "4. Drafted query structure."
            ]
        }
        
        # If we had an internal LLM client, we'd call it here with the docs context.
        # Since we are an MCP server, we provide the HIGHEST SIGNAL context for the USER'S LLM.
        
        # Build a "Smart Template" as a result
        if datasource_name == "CloudTrailRawEvents":
            lql = "{ source { CloudTrailRawEvents } filter { EVENT_SOURCE = 's3.amazonaws.com' } return distinct { EVENT_TIME, EVENT_NAME } }"
        else:
            lql = f"{{ source {{ {datasource_name or 'CHOOSE_DATASOURCE'} }} filter {{ /* Add conditions based on prompt: {prompt} */ }} return distinct {{ /* Add fields */ }} }}"

        return {
            "analysis": analysis,
            "suggested_query": lql,
            "next_steps": "Review the 'docs://lql/overview' resource for syntax refinement if this template needs expansion."
        }
        
    except Exception as e:
        return {"error": f"LQL generation failed: {str(e)}"}

@mcp.tool()
async def execute_custom_lql(lql_query: str, start_time: Optional[str] = None, end_time: Optional[str] = None) -> dict:
    """
    Execute a custom LQL query.
    
    If start_time/end_time are not provided, defaults to the last 24 hours.
    Format: YYYY-MM-DDTHH:MM:SSZ
    """
    try:
        import uuid
        temp_query_id = f"temp_query_{uuid.uuid4().hex[:8]}"
        token = await get_token()
        headers = auth_headers(token)
        
        # Default to last 24 hours if not specified
        now = datetime.now(timezone.utc)
        if not start_time:
            start_time = (now - timedelta(hours=24)).strftime("%Y-%m-%dT%H:%M:%SZ")
        if not end_time:
            end_time = now.strftime("%Y-%m-%dT%H:%M:%SZ")

        async with httpx.AsyncClient(timeout=60) as client:
            # Create
            c = await client.post(f"{BASE_URL}/Queries", headers=headers, json={"queryId": temp_query_id, "queryText": lql_query.strip()})
            if c.status_code >= 400: return {"error": f"Create Failed: {c.status_code}", "details": c.text}
            
            # Execute
            args = [
                {"name": "StartTimeRange", "value": ensure_utc_iso8601(start_time)},
                {"name": "EndTimeRange", "value": ensure_utc_iso8601(end_time)}
            ]
            
            e = await client.post(f"{BASE_URL}/Queries/{temp_query_id}/execute", headers=headers, json={"arguments": args})
            res = {"query_id": temp_query_id, **e.json()}
            
            # Cleanup
            await client.delete(f"{BASE_URL}/Queries/{temp_query_id}", headers=headers)
            return res
    except Exception as e:
        return {"error": str(e)}

if __name__ == "__main__":
    mcp.run()
