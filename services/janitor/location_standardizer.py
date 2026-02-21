"""
Enhanced Location Standardizer - Parses and normalizes Dominican Republic locations.
Handles variations like "Piantini", "Piantini, Santo Domingo", "Piantini Santo Domingo D.N.", etc.
"""

import re
from typing import Optional, Tuple


# Canonical sector → city mappings
SECTOR_TO_CITY = {
    # Santo Domingo (Distrito Nacional)
    "piantini": "Santo Domingo",
    "naco": "Santo Domingo",
    "evaristo morales": "Santo Domingo",
    "bella vista": "Santo Domingo",
    "gazcue": "Santo Domingo",
    "la esperilla": "Santo Domingo",
    "esperilla": "Santo Domingo",
    "paraíso": "Santo Domingo",
    "paraiso": "Santo Domingo",
    "serrallés": "Santo Domingo",
    "serralles": "Santo Domingo",
    "julieta morales": "Santo Domingo",
    "los cacicazgos": "Santo Domingo",
    "cacicazgos": "Santo Domingo",
    "los prados": "Santo Domingo",
    "prados": "Santo Domingo",
    "ensanche la fe": "Santo Domingo",
    "zona universitaria": "Santo Domingo",
    "arroyo hondo": "Santo Domingo",
    "arroyo hondo viejo": "Santo Domingo",
    "los ríos": "Santo Domingo",
    "los rios": "Santo Domingo",
    "renacimiento": "Santo Domingo",
    "el millón": "Santo Domingo",
    "el millon": "Santo Domingo",
    "la julia": "Santo Domingo",
    "el vergel": "Santo Domingo",
    "quisqueya": "Santo Domingo",
    "mirador norte": "Santo Domingo",
    "mirador sur": "Santo Domingo",
    "ensanche quisqueya": "Santo Domingo",
    "miraflores": "Santo Domingo",
    "la agustina": "Santo Domingo",
    "ciudad colonial": "Santo Domingo",
    "zona colonial": "Santo Domingo",
    
    # Santo Domingo Este
    "los mina": "Santo Domingo Este",
    "alma rosa": "Santo Domingo Este",
    "mendoza": "Santo Domingo Este",
    "isabelita": "Santo Domingo Este",
    "san isidro": "Santo Domingo Este",
    "los tres brazos": "Santo Domingo Este",
    
    # Santo Domingo Norte
    "villa mella": "Santo Domingo Norte",
    "sabana perdida": "Santo Domingo Norte",
    "los alcarrizos": "Santo Domingo Norte",
    
    # Santo Domingo Oeste
    "los alamos": "Santo Domingo Oeste",
    "herrera": "Santo Domingo Oeste",
    "manoguayabo": "Santo Domingo Oeste",
    
    # Santiago
    "los jardines": "Santiago",
    "reparto del este": "Santiago",
    "la trinitaria": "Santiago",
    "cerros de gurabo": "Santiago",
    "gurabo": "Santiago",
    "bella vista santiago": "Santiago",
    "los ciruelitos": "Santiago",
    "pontezuela": "Santiago",
    
    # Punta Cana Area
    "bávaro": "Punta Cana",
    "bavaro": "Punta Cana",
    "cap cana": "Punta Cana",
    "cocotal": "Punta Cana",
    "los corales": "Punta Cana",
    "el cortecito": "Punta Cana",
    "downtown punta cana": "Punta Cana",
    "punta cana village": "Punta Cana",
    
    # Puerto Plata
    "sosúa": "Puerto Plata",
    "sosua": "Puerto Plata",
    "cabarete": "Puerto Plata",
    "playa dorada": "Puerto Plata",
    "costambar": "Puerto Plata",
    
    # Samaná
    "las terrenas": "Samaná",
    "las galeras": "Samaná",
    
    # La Romana
    "casa de campo": "La Romana",
    "bayahibe": "La Romana",
    
    # La Vega
    "jarabacoa": "La Vega",
    "constanza": "La Vega",
}

# Canonical sector name mappings (standardize spelling)
SECTOR_CANONICAL = {
    "esperilla": "La Esperilla",
    "la esperilla": "La Esperilla",
    "cacicazgos": "Los Cacicazgos",
    "los cacicazgos": "Los Cacicazgos",
    "prados": "Los Prados",
    "los prados": "Los Prados",
    "rios": "Los Ríos",
    "los rios": "Los Ríos",
    "los ríos": "Los Ríos",
    "millon": "El Millón",
    "el millon": "El Millón",
    "el millón": "El Millón",
    "paraiso": "Paraíso",
    "paraíso": "Paraíso",
    "serralles": "Serrallés",
    "serrallés": "Serrallés",
    "bavaro": "Bávaro",
    "bávaro": "Bávaro",
    "sosua": "Sosúa",
    "sosúa": "Sosúa",
    "samana": "Samaná",
    "samaná": "Samaná",
    # Common abbreviations
    "sto dgo": "Santo Domingo",
    "santo domingo": "Santo Domingo",
    "santo domingo de guzmán": "Santo Domingo",
    "dn": "Santo Domingo",
    "d.n.": "Santo Domingo",
    "distrito nacional": "Santo Domingo",
    "sd": "Santo Domingo",
    "sde": "Santo Domingo Este",
    "sdn": "Santo Domingo Norte",
    "sdo": "Santo Domingo Oeste",
}

# City aliases to canonical form
CITY_CANONICAL = {
    "sto dgo": "Santo Domingo",
    "sto. dgo.": "Santo Domingo",
    "santo domingo de guzmán": "Santo Domingo",
    "dn": "Santo Domingo",
    "d.n.": "Santo Domingo",
    "distrito nacional": "Santo Domingo",
    "sd": "Santo Domingo",
    "santo domingo este": "Santo Domingo Este",
    "sde": "Santo Domingo Este",
    "santo domingo norte": "Santo Domingo Norte",
    "sdn": "Santo Domingo Norte",
    "santo domingo oeste": "Santo Domingo Oeste",
    "sdo": "Santo Domingo Oeste",
    "stgo": "Santiago",
    "santiago de los caballeros": "Santiago",
    "punta cana": "Punta Cana",
    "higüey": "Punta Cana",
    "higuey": "Punta Cana",
    "puerto plata": "Puerto Plata",
    "pp": "Puerto Plata",
    "la romana": "La Romana",
    "samaná": "Samaná",
    "samana": "Samaná",
    "la vega": "La Vega",
}


def normalize_text(text: str) -> str:
    """Normalize text for matching."""
    if not text:
        return ""
    text = text.lower().strip()
    # Remove common suffixes/prefixes
    text = re.sub(r'\s*(d\.?n\.?|rd|república dominicana)$', '', text, flags=re.IGNORECASE)
    text = re.sub(r'^(sector|barrio|urb\.?|urbanización|ens\.?|ensanche|colonia)\s+', '', text)
    text = re.sub(r'\s+', ' ', text)  # Collapse spaces
    return text.strip()


def parse_combined_location(raw_text: str) -> Tuple[Optional[str], Optional[str]]:
    """
    Parse a combined location string like "Piantini, Santo Domingo D.N."
    Returns (sector, city) tuple.
    """
    if not raw_text:
        return None, None
    
    text = raw_text.strip()
    
    # Split by common separators
    parts = re.split(r'[,\-–—/]', text)
    parts = [p.strip() for p in parts if p.strip()]
    
    if len(parts) == 0:
        return None, None
    
    if len(parts) == 1:
        # Single value - check if it's a known sector or city
        normalized = normalize_text(parts[0])
        
        if normalized in SECTOR_TO_CITY:
            sector = SECTOR_CANONICAL.get(normalized, parts[0].strip().title())
            city = SECTOR_TO_CITY[normalized]
            return sector, city
        
        if normalized in CITY_CANONICAL:
            return None, CITY_CANONICAL[normalized]
        
        # Unknown single value - return as-is
        return parts[0].strip().title(), None
    
    # Multiple parts - first is likely sector, rest might be city
    sector_raw = parts[0]
    city_raw = " ".join(parts[1:])
    
    return standardize_location(sector_raw, city_raw)


def standardize_location(sector: Optional[str], city: Optional[str]) -> Tuple[Optional[str], Optional[str]]:
    """
    Standardize sector and city to canonical forms.
    """
    std_sector = None
    std_city = None
    
    # Process sector
    if sector:
        sector_normalized = normalize_text(sector)
        
        # Check if sector contains city info (e.g., "Piantini Santo Domingo")
        if " " in sector_normalized:
            parsed_sector, parsed_city = parse_combined_location(sector)
            if parsed_sector and parsed_city:
                sector_normalized = normalize_text(parsed_sector)
                if not city:
                    city = parsed_city
        
        # Get canonical sector name
        if sector_normalized in SECTOR_CANONICAL:
            std_sector = SECTOR_CANONICAL[sector_normalized]
        elif sector_normalized in SECTOR_TO_CITY:
            std_sector = sector.strip().title()
        else:
            std_sector = sector.strip().title()
        
        # Get city from sector if not provided
        if not city and sector_normalized in SECTOR_TO_CITY:
            std_city = SECTOR_TO_CITY[sector_normalized]
    
    # Process city
    if city:
        city_normalized = normalize_text(city)
        
        if city_normalized in CITY_CANONICAL:
            std_city = CITY_CANONICAL[city_normalized]
        else:
            std_city = city.strip().title()
    
    # Final cleanup
    if std_sector:
        std_sector = std_sector.strip()
    if std_city:
        std_city = std_city.strip()
    
    return std_sector, std_city


def get_city_for_sector(sector: str) -> Optional[str]:
    """Get the canonical city for a known sector."""
    normalized = normalize_text(sector)
    return SECTOR_TO_CITY.get(normalized)


# Run as standalone test
if __name__ == "__main__":
    test_cases = [
        ("Piantini", None),
        ("Piantini", "Santo Domingo"),
        ("Piantini, Santo Domingo D.N.", None),
        ("piantini santo domingo", None),
        ("NACO", "DN"),
        ("La Esperilla", "Sto Dgo"),
        ("Bavaro", "Punta Cana"),
        ("Los Cacicazgos", "Distrito Nacional"),
        ("Bella Vista", None),
        ("Unknown Sector", "Random City"),
        ("sector piantini", "santo domingo de guzmán"),
    ]
    
    print("Location Standardization Tests")
    print("=" * 70)
    for sector, city in test_cases:
        std_sector, std_city = standardize_location(sector, city)
        print(f"\n  Input:  sector='{sector}' | city='{city}'")
        print(f"  Output: sector='{std_sector}' | city='{std_city}'")
