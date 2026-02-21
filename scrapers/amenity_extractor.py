"""
Shared amenity keyword extractor for all DR real estate scrapers.

Scans description / raw page text for known amenity keywords (Spanish + English)
and returns a deduplicated list of canonical Spanish labels.

Usage:
    from scrapers.amenity_extractor import extract_amenities_from_text
    amenities = extract_amenities_from_text(description or "")
"""

import re
from typing import List

# (regex pattern, canonical Spanish label)
_AMENITY_RULES: List[tuple] = [
    (r'piscina|\bpool\b',                               'Piscina'),
    (r'\bgym\b|gimnasio',                               'Gimnasio'),
    (r'parqueo|\bparking\b|garaje|garage',              'Parqueo'),
    (r'terraza|\bterrace\b',                            'Terraza'),
    (r'balc[oó]n|\bbalcony\b',                         'Balcón'),
    (r'jard[ií]n|\bgarden\b',                          'Jardín'),
    (r'amueblad|\bfurnished\b',                         'Amueblado'),
    (r'seguridad 24|vigilancia|\bgated\b',              'Seguridad 24h'),
    (r'elevador|ascensor|\belevator\b',                 'Elevador'),
    (r'aire acondicionado|\ba/c\b|air cond',            'Aire Acondicionado'),
    (r'jacuzzi|whirlpool',                              'Jacuzzi'),
    (r'lavander[ií]a|\blaundry\b',                     'Lavandería'),
    (r'dep[oó]sito|\bbodega\b|\bstorage\b',           'Depósito'),
    (r'vista al mar|ocean view|sea view',               'Vista al mar'),
    (r'frente al mar|beachfront|beach front',           'Frente al mar'),
    (r'\bcancha\b|\bcourt\b',                           'Cancha deportiva'),
    (r'sal[oó]n social|club ?house|clubhouse',         'Salón social'),
    (r'\bconcierge\b|recepci[oó]n 24',                'Concierge'),
    (r'generador|planta el[eé]ctrica',                 'Planta eléctrica'),
    (r'\bbbq\b|barbecue|parrilla',                      'BBQ / Parrilla'),
    (r'roof ?top|rooftop|azotea',                       'Rooftop'),
    (r'\bsauna\b',                                      'Sauna'),
    (r'\bspa\b',                                        'Spa'),
    (r'\bwifi\b|wi-fi|internet incluido',               'Wi-Fi'),
    (r'paneles solares|solar panel',                    'Paneles solares'),
    (r'\bcisterna\b|\baljibe\b',                        'Cisterna'),
    (r'\bpatio\b',                                      'Patio'),
    (r'\blobby\b',                                      'Lobby'),
    (r'cuarto de servicio|maid.?room|cuarto de maid',   'Cuarto de servicio'),
    (r'walk.?in closet|closet amplio',                  'Walk-in Closet'),
    (r'smart home|dom[oó]tica',                        'Smart Home'),
    (r'area de juegos|play ?ground|zona infantil',      'Área de juegos'),
]


def extract_amenities_from_text(text: str) -> List[str]:
    """
    Scan text for known amenity keywords.
    Returns a deduplicated list of canonical Spanish amenity labels.
    """
    if not text:
        return []
    t = text.lower()
    return [label for pattern, label in _AMENITY_RULES if re.search(pattern, t)]


def merge_amenities(scraped: List[str], from_text: List[str]) -> List[str]:
    """
    Merge DOM-scraped amenities (primary) with text-extracted ones (fallback).
    DOM-scraped items always come first; duplicates are removed case-insensitively.
    """
    seen = set()
    merged = []
    for item in list(scraped) + list(from_text):
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            merged.append(item.strip())
    return merged
