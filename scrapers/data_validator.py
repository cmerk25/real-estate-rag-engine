"""
Data Validator - Validates property data before saving to database.
Rejects incomplete or garbage data to keep the database clean.
"""

import re
from typing import Dict, Any, Tuple, List


# Bad title patterns - reject if title matches these
BAD_TITLE_PATTERNS = [
    r'^resumen$',
    r'^búsqueda',
    r'^busqueda',
    r'^search',
    r'^resultados',
    r'^results',
    r'^home$',
    r'^inicio$',
    r'^error',
    r'^404',
    r'^página no encontrada',
    r'^propiedades$',
    r'^properties$',
    r'^loading',
    r'^cargando',
    # Person names only (First Last pattern without property keywords)
    r'^[A-ZÁÉÍÓÚÑ][a-záéíóúñ]+\s+[A-ZÁÉÍÓÚÑ][a-záéíóúñ]+$',
    # Titles with embedded prices (| US$xxx pattern)
    r'\|\s*US\$\d',
    r'\|\s*USD\s*\d',
    r'\$\d[\d,]+$',
]

# Bad sector patterns - reject if sector matches these
BAD_SECTOR_PATTERNS = [
    r'^[0-9]+$',             # Pure numbers like "1", "2", "3"
    r'^[0-9]+\.?[0-9]*\s*mt',  # "803.5 Mt2", "500 mt2"
    r'^[0-9]+\.?[0-9]*\s*m2',  # "200 m2"
    r'^[0-9]+\.?[0-9]*\s*m²',  # "150 m²"
    r'^[0-9,\.]+$',           # Numbers with separators
    r'^\$',                   # Prices
    r'^usd',
    r'^dop',
    r'^rd\$',
]

# Minimum requirements
MIN_TITLE_LENGTH = 5
MIN_SECTOR_LENGTH = 3


def validate_property(data: Dict[str, Any]) -> Tuple[bool, List[str]]:
    """
    Validate property data before saving.
    
    Returns:
        Tuple of (is_valid, list_of_issues)
    """
    issues = []
    
    # Check required fields exist
    if not data:
        return False, ["Empty data"]
    
    title = data.get('title', '') or ''
    sector = data.get('sector', '') or ''
    source_url = data.get('source_url') or data.get('url', '')
    
    # === Title Validation ===
    title_lower = title.lower().strip()
    
    # Check title exists and has minimum length
    if not title or len(title.strip()) < MIN_TITLE_LENGTH:
        issues.append(f"Title too short: '{title}'")
    
    # Check for bad title patterns
    for pattern in BAD_TITLE_PATTERNS:
        if re.search(pattern, title_lower, re.IGNORECASE):
            issues.append(f"Bad title pattern: '{title}' matches '{pattern}'")
            break
    
    # === Sector Validation ===
    sector_lower = sector.lower().strip()
    
    # Check sector has minimum length (if provided)
    if sector and len(sector.strip()) < MIN_SECTOR_LENGTH:
        issues.append(f"Sector too short: '{sector}'")
    
    # Check for bad sector patterns
    for pattern in BAD_SECTOR_PATTERNS:
        if re.search(pattern, sector_lower, re.IGNORECASE):
            issues.append(f"Bad sector pattern: '{sector}' matches '{pattern}'")
            # Clear sector so it's not saved (but don't reject property)
            data['sector'] = None
            break
    
    # === URL Validation ===
    if not source_url:
        issues.append("Missing source URL")
    
    # === Price Validation (warning only) ===
    price = data.get('price')
    if price is not None:
        if price <= 0:
            issues.append("Invalid price: <= 0")
        elif price > 100000000:  # 100 million seems too high
            issues.append(f"Suspicious price: {price}")
    
    # Determine if valid (critical issues only)
    critical_issues = [i for i in issues if 'title' in i.lower() and 'pattern' in i.lower()]
    is_valid = len(critical_issues) == 0
    
    return is_valid, issues


def clean_property_data(data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Clean property data before validation.
    Strips whitespace, normalizes values, etc.
    """
    if not data:
        return data
    
    # Clean title
    if data.get('title'):
        data['title'] = data['title'].strip()
        # Remove excessive whitespace
        data['title'] = re.sub(r'\s+', ' ', data['title'])
    
    # Clean sector
    if data.get('sector'):
        data['sector'] = data['sector'].strip()
        data['sector'] = re.sub(r'\s+', ' ', data['sector'])
    
    # Clean city
    if data.get('city'):
        data['city'] = data['city'].strip()
    
    return data


def is_valid_property(data: Dict[str, Any], log_issues: bool = True) -> bool:
    """
    Simple boolean check for property validity.
    Logs issues if requested.
    """
    data = clean_property_data(data)
    is_valid, issues = validate_property(data)
    
    if not is_valid and log_issues:
        print(f"⚠️ REJECTED: {data.get('title', 'Unknown')[:50]} - {issues}")
    
    return is_valid


# Quick test
if __name__ == "__main__":
    test_cases = [
        {"title": "Resumen", "sector": "Piantini"},  # Bad title
        {"title": "Búsqueda | Plusval", "sector": "Naco"},  # Bad title
        {"title": "Nice apartment", "sector": "803.5 Mt2"},  # Bad sector
        {"title": "Nice apartment", "sector": "3"},  # Bad sector (pure number)
        {"title": "Apartamento en Piantini", "sector": "Piantini", "price": 150000},  # Good
        {"title": "Casa en Naco", "sector": "Naco", "source_url": "http://test.com"},  # Good
    ]
    
    print("Property Validation Tests:")
    print("=" * 60)
    for data in test_cases:
        is_valid, issues = validate_property(data.copy())
        status = "[OK] VALID" if is_valid else "[ERROR] REJECTED"
        print(f"\n  {status}: {data.get('title')}")
        if issues:
            for issue in issues:
                print(f"    - {issue}")
