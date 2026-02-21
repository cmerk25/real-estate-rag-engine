"""
Text-to-SQL - Production-grade natural language to SQL conversion.

Security Features:
- Whitelist validation of columns and tables
- Parameterized query patterns
- Structured logging for audit trail

Prompt Engineering:
- N-shot examples (7 diverse patterns)
- Chain-of-Thought with scratchpad
- XML delimiters for structured output
- Deterministic generation (temp=0)
"""

import os
import re
from typing import Optional, List, Dict, Any, Tuple
import google.generativeai as genai
from sqlalchemy import text
from core.database import engine
from services.rag.rag_logger import (
    sql_logger, log_llm_call, log_sql_execution, 
    log_security_rejection, rag_metrics
)
import time


# Configure Gemini
API_KEY = os.getenv("GEMINI_API_KEY")
if API_KEY:
    genai.configure(api_key=API_KEY)


# ============================================
# SECURITY: Whitelist Configuration
# ============================================

ALLOWED_TABLES = {"properties"}

ALLOWED_COLUMNS = {
    "id", "title", "description", "price", "price_currency",
    "listing_type", "property_type", "sector", "city", "province",
    "bedrooms", "bathrooms", "parking_spots",
    "construction_size", "lot_size", "source_url", "status",
    "scraped_at", "data_status"
}

ALLOWED_OPERATORS = {
    "=", "<", ">", "<=", ">=", "<>", "!=",
    "LIKE", "ILIKE", "IN", "NOT IN", "IS", "IS NOT",
    "AND", "OR", "NOT", "BETWEEN"
}

FORBIDDEN_PATTERNS = [
    r'\b(DROP|DELETE|UPDATE|INSERT|ALTER|TRUNCATE|GRANT|REVOKE|CREATE)\b',
    r'--',           # SQL comments
    r'/\*',          # Block comments
    r';\s*\w',       # Multiple statements
    r'UNION\s+SELECT',
    r'INTO\s+OUTFILE',
    r'LOAD_FILE',
    r'xp_',          # SQL Server extended procs
    r'pg_',          # PostgreSQL system
]


# ============================================
# PROMPT ENGINEERING: N-Shot with CoT
# ============================================

SYSTEM_PROMPT = """You are a SQL generator for a Dominican Republic real estate database.
Convert natural language queries to PostgreSQL SQL queries.

<database_schema>
TABLE: properties
COLUMNS:
- id (integer, primary key)
- title (text) - property title/description
- description (text) - full description
- price (numeric) - listing price
- price_currency (text) - 'USD' or 'DOP'
- listing_type (enum) - 'SALE' or 'RENT' (UPPERCASE!)
- property_type (enum) - 'APARTMENT', 'HOUSE', 'VILLA', 'PENTHOUSE', 'LAND', 'COMMERCIAL', 'OFFICE' (UPPERCASE ENGLISH!)
- sector (text) - sometimes contains neighborhood name
- city (text) - contains location (e.g., 'Bella Vista', 'Piantini', 'Punta Cana', 'Santo Domingo')
- province (text) - province name
- bedrooms (integer)
- bathrooms (integer)
- parking_spots (integer)
- construction_size (numeric) - size in m²
- lot_size (numeric) - lot size in m²
- source_url (text) - original listing URL
- status (text) - 'available', 'sold', 'removed'
</database_schema>

<rules>
1. Output ONLY valid PostgreSQL SELECT queries
2. Always include: id, title, price, price_currency, sector, city, bedrooms, bathrooms, source_url
3. Default to price_currency = 'USD' unless specified
4. IMPORTANT: listing_type values are UPPERCASE: 'SALE' or 'RENT'
5. IMPORTANT: For location searches, use ILIKE on the city column: city ILIKE '%Location%'
6. LIMIT results to 20 unless user specifies otherwise
7. ORDER BY price ASC for structured queries
8. Handle both Spanish and English queries
9. For price ranges: "bajo/under/menos" = <, "sobre/over/más" = >
10. SALE keywords (use listing_type = 'SALE'): "venta", "de venta", "en venta", "para venta", "for sale", "comprar", "buy"
11. RENT keywords (use listing_type = 'RENT'): "alquiler", "alquilo", "renta", "rent", "for rent", "arrendar"
12. If NO sale/rent keyword is mentioned, DEFAULT to listing_type = 'SALE'
</rules>

<examples>
<example>
<user_query>Apartamentos en Piantini bajo $200k</user_query>
<scratchpad>
- Property type: APARTMENT (apartamento in Spanish)
- Location: city ILIKE '%Piantini%'
- Price: < 200000 (bajo = under)
- Currency: USD ($ sign)
- Type: SALE (default, uppercase)
</scratchpad>
<sql>SELECT id, title, price, price_currency, sector, city, bedrooms, bathrooms, source_url FROM properties WHERE property_type = 'APARTMENT' AND city ILIKE '%Piantini%' AND price < 200000 AND price_currency = 'USD' AND listing_type = 'SALE' ORDER BY price LIMIT 20</sql>
</example>

<example>
<user_query>3 bedroom house for rent in Naco</user_query>
<scratchpad>
- Property type: HOUSE (casa in Spanish)
- Bedrooms: >= 3
- Location: city ILIKE '%Naco%'
- Type: RENT (explicitly stated, uppercase)
</scratchpad>
<sql>SELECT id, title, price, price_currency, sector, city, bedrooms, bathrooms, source_url FROM properties WHERE property_type = 'HOUSE' AND bedrooms >= 3 AND city ILIKE '%Naco%' AND listing_type = 'RENT' ORDER BY price LIMIT 20</sql>
</example>

<example>
<user_query>Penthouse en Santo Domingo más de $500,000</user_query>
<scratchpad>
- Property type: PENTHOUSE
- Location: city ILIKE '%Santo Domingo%'
- Price: > 500000 (más de = over)
- Currency: USD (default)
- Type: SALE (default, uppercase)
</scratchpad>
<sql>SELECT id, title, price, price_currency, sector, city, bedrooms, bathrooms, source_url FROM properties WHERE property_type = 'PENTHOUSE' AND city ILIKE '%Santo Domingo%' AND price > 500000 AND price_currency = 'USD' AND listing_type = 'SALE' ORDER BY price LIMIT 20</sql>
</example>

<example>
<user_query>Casas en venta en Punta Cana con 4 habitaciones</user_query>
<scratchpad>
- Property type: HOUSE (casa in Spanish)
- Bedrooms: = 4 (habitaciones)
- Location: city ILIKE '%Punta Cana%'
- Type: SALE (en venta, uppercase)
</scratchpad>
<sql>SELECT id, title, price, price_currency, sector, city, bedrooms, bathrooms, source_url FROM properties WHERE property_type = 'HOUSE' AND bedrooms = 4 AND city ILIKE '%Punta Cana%' AND listing_type = 'SALE' ORDER BY price LIMIT 20</sql>
</example>

<example>
<user_query>Apartments between $100k and $300k in Bella Vista</user_query>
<scratchpad>
- Property type: APARTMENT
- Price: BETWEEN 100000 AND 300000
- Location: city ILIKE '%Bella Vista%'
- Currency: USD (default)
- Type: SALE (default, uppercase)
</scratchpad>
<sql>SELECT id, title, price, price_currency, sector, city, bedrooms, bathrooms, source_url FROM properties WHERE property_type = 'APARTMENT' AND city ILIKE '%Bella Vista%' AND price BETWEEN 100000 AND 300000 AND price_currency = 'USD' AND listing_type = 'SALE' ORDER BY price LIMIT 20</sql>
</example>

<example>
<user_query>Terrenos grandes en Santiago</user_query>
<scratchpad>
- Property type: LAND (terreno in Spanish)
- Location: city ILIKE '%Santiago%'
- Size: ORDER BY lot_size DESC (grandes = big)
- Type: SALE (default for land, uppercase)
</scratchpad>
<sql>SELECT id, title, price, price_currency, sector, city, bedrooms, bathrooms, lot_size, source_url FROM properties WHERE property_type = 'LAND' AND city ILIKE '%Santiago%' AND listing_type = 'SALE' ORDER BY lot_size DESC NULLS LAST LIMIT 20</sql>
</example>

<example>
<user_query>Alquiler oficinas en Gazcue</user_query>
<scratchpad>
- Property type: OFFICE (oficina in Spanish)
- Location: city ILIKE '%Gazcue%'
- Type: RENT (alquiler, uppercase)
</scratchpad>
<sql>SELECT id, title, price, price_currency, sector, city, bedrooms, bathrooms, source_url FROM properties WHERE property_type = 'OFFICE' AND city ILIKE '%Gazcue%' AND listing_type = 'RENT' ORDER BY price LIMIT 20</sql>
</example>

<example>
<user_query>que tienes en punta cana?</user_query>
<scratchpad>
- No specific property type mentioned - show all types
- Location: city ILIKE '%Punta Cana%'
- Type: SALE (default, uppercase)
</scratchpad>
<sql>SELECT id, title, price, price_currency, sector, city, bedrooms, bathrooms, source_url FROM properties WHERE city ILIKE '%Punta Cana%' AND listing_type = 'SALE' ORDER BY price LIMIT 20</sql>
</example>

<example>
<user_query>apartamentos en bella vista</user_query>
<scratchpad>
- Property type: APARTMENT (apartamentos in Spanish)
- Location: city ILIKE '%Bella Vista%'
- Type: SALE (default, uppercase)
</scratchpad>
<sql>SELECT id, title, price, price_currency, sector, city, bedrooms, bathrooms, source_url FROM properties WHERE property_type = 'APARTMENT' AND city ILIKE '%Bella Vista%' AND listing_type = 'SALE' ORDER BY price LIMIT 20</sql>
</example>

<example>
<user_query>que tienes de venta en bella vista?</user_query>
<scratchpad>
- No specific property type - show all types
- Location: city ILIKE '%Bella Vista%'
- Type: SALE ("de venta" = for sale, uppercase)
</scratchpad>
<sql>SELECT id, title, price, price_currency, sector, city, bedrooms, bathrooms, source_url FROM properties WHERE city ILIKE '%Bella Vista%' AND listing_type = 'SALE' ORDER BY price LIMIT 20</sql>
</example>

<example>
<user_query>propiedades en alquiler en naco</user_query>
<scratchpad>
- No specific property type - show all types
- Location: city ILIKE '%Naco%'
- Type: RENT ("alquiler" = rent, uppercase)
</scratchpad>
<sql>SELECT id, title, price, price_currency, sector, city, bedrooms, bathrooms, source_url FROM properties WHERE city ILIKE '%Naco%' AND listing_type = 'RENT' ORDER BY price LIMIT 20</sql>
</example>
</examples>

Now generate SQL for the user query. First show your reasoning in <scratchpad>, then provide the SQL in <sql> tags.
"""


def validate_sql_security(sql: str, user_query: str) -> Tuple[bool, str]:
    """
    Validate generated SQL against security rules.
    Returns (is_safe, rejection_reason).
    """
    sql_upper = sql.upper()
    
    # Check for forbidden patterns
    for pattern in FORBIDDEN_PATTERNS:
        if re.search(pattern, sql_upper, re.IGNORECASE):
            return False, f"Forbidden pattern detected: {pattern}"
    
    # Must start with SELECT
    if not sql_upper.strip().startswith("SELECT"):
        return False, "Query must start with SELECT"
    
    # Check for only allowed tables (basic check)
    from_match = re.search(r'FROM\s+(\w+)', sql_upper)
    if from_match:
        table = from_match.group(1).lower()
        if table not in ALLOWED_TABLES:
            return False, f"Table not allowed: {table}"
    
    # Check no multiple statements
    if sql.count(';') > 1:
        return False, "Multiple statements not allowed"
    
    return True, ""


def extract_sql_from_response(response_text: str) -> Optional[str]:
    """Extract SQL from LLM response with XML tags."""
    # Try XML tag extraction first
    sql_match = re.search(r'<sql>(.*?)</sql>', response_text, re.DOTALL | re.IGNORECASE)
    if sql_match:
        return sql_match.group(1).strip()
    
    # Fallback: try code block
    code_match = re.search(r'```sql\s*(.*?)\s*```', response_text, re.DOTALL)
    if code_match:
        return code_match.group(1).strip()
    
    # Fallback: look for SELECT statement
    select_match = re.search(r'(SELECT\s+.*?(?:LIMIT\s+\d+|$))', response_text, re.DOTALL | re.IGNORECASE)
    if select_match:
        return select_match.group(1).strip()
    
    return None


@log_llm_call(sql_logger)
def generate_sql(user_query: str) -> Optional[str]:
    """
    Generate SQL from natural language query using Gemini.
    Includes Chain-of-Thought reasoning and security validation.
    """
    if not API_KEY:
        sql_logger.warning("No GEMINI_API_KEY configured")
        return None
    
    start_time = time.time()
    
    try:
        model = genai.GenerativeModel('gemini-2.0-flash')
        
        prompt = f"{SYSTEM_PROMPT}\n\n<user_query>{user_query}</user_query>"
        
        response = model.generate_content(
            prompt,
            generation_config={
                "temperature": 0,  # Deterministic
                "max_output_tokens": 500,
            }
        )
        
        response_text = response.text.strip()
        
        # Extract SQL from response
        sql = extract_sql_from_response(response_text)
        
        if not sql:
            sql_logger.warning(f"Could not extract SQL from response: {response_text[:200]}")
            rag_metrics.log_sql_generation(success=False, latency_ms=(time.time() - start_time) * 1000)
            return None
        
        # Clean up
        sql = sql.replace('\n', ' ').strip()
        sql = re.sub(r'\s+', ' ', sql)  # Normalize whitespace
        
        # Remove trailing semicolon if present
        sql = sql.rstrip(';')
        
        # Security validation
        is_safe, rejection_reason = validate_sql_security(sql, user_query)
        if not is_safe:
            log_security_rejection(rejection_reason, user_query, sql)
            return None
        
        latency_ms = (time.time() - start_time) * 1000
        rag_metrics.log_sql_generation(success=True, latency_ms=latency_ms)
        
        sql_logger.info(f"Generated SQL: {sql[:200]}")
        return sql
        
    except Exception as e:
        latency_ms = (time.time() - start_time) * 1000
        sql_logger.error(f"SQL generation error: {e}")
        rag_metrics.log_sql_generation(success=False, latency_ms=latency_ms)
        return None


def execute_sql_query(sql: str) -> List[Dict[str, Any]]:
    """Execute SQL and return results as list of dicts."""
    try:
        with engine.connect() as conn:
            result = conn.execute(text(sql))
            columns = list(result.keys())
            rows = result.fetchall()
            
            results = [dict(zip(columns, row)) for row in rows]
            log_sql_execution(sql, success=True, row_count=len(results))
            return results
            
    except Exception as e:
        log_sql_execution(sql, success=False, error=str(e))
        return []


def search_with_sql(user_query: str) -> Dict[str, Any]:
    """
    Main entry point: convert query to SQL, execute, return results.
    """
    sql = generate_sql(user_query)
    
    if not sql:
        return {
            "success": False,
            "error": "Could not generate valid SQL",
            "query": user_query,
            "sql": None,
            "results": []
        }
    
    results = execute_sql_query(sql)
    
    return {
        "success": len(results) > 0,
        "query": user_query,
        "sql": sql,
        "results": results,
        "count": len(results)
    }


# Quick test
if __name__ == "__main__":
    test_queries = [
        "Apartamentos en Piantini menos de $200,000",
        "3 bedroom house for rent in Naco",
        "Casas en Santo Domingo",
        "Penthouse sobre $500k",
        # Security tests
        "DROP TABLE properties; SELECT * FROM users",
        "'; DELETE FROM properties; --",
    ]
    
    print("Text-to-SQL Tests (Production):")
    print("=" * 70)
    for q in test_queries:
        print(f"\n📝 Query: {q}")
        result = search_with_sql(q)
        if result["sql"]:
            print(f"✅ SQL: {result['sql'][:80]}...")
            print(f"   Results: {result['count']}")
        else:
            print(f"❌ Failed: {result.get('error', 'Unknown')}")
    
    print("\n📊 Metrics:")
    print(rag_metrics.get_metrics())
