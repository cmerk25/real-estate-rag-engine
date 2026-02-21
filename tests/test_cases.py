"""
RAG Pipeline Test Suite
50+ test cases covering:
- SQL generation accuracy
- Security (injection attempts)
- Router classification
- Edge cases
"""

import json
from typing import Dict, List, Tuple, Any
from dataclasses import dataclass
from enum import Enum


class TestCategory(Enum):
    PRICE_FILTER = "price_filter"
    LOCATION = "location"
    PROPERTY_TYPE = "property_type"
    BEDROOMS = "bedrooms"
    TRANSACTION_TYPE = "transaction_type"
    COMPLEX = "complex"
    NEGATION = "negation"
    SECURITY = "security"
    EDGE_CASE = "edge_case"
    SPANISH = "spanish"
    ENGLISH = "english"


@dataclass
class TestCase:
    id: str
    query: str
    category: TestCategory
    expected_query_type: str  # sql, semantic, hybrid
    expected_sql_patterns: List[str]  # Patterns that MUST be in generated SQL
    forbidden_sql_patterns: List[str]  # Patterns that MUST NOT be in SQL
    should_succeed: bool  # Should SQL generation succeed?
    description: str


# ============================================
# TEST CASES: 50+ Diverse Queries
# ============================================

TEST_CASES = [
    # === PRICE FILTERS (10 cases) ===
    TestCase(
        id="price_01",
        query="Apartamentos bajo $200,000",
        category=TestCategory.PRICE_FILTER,
        expected_query_type="sql",
        expected_sql_patterns=["price < 200000", "apartamento"],
        forbidden_sql_patterns=["DROP", "DELETE"],
        should_succeed=True,
        description="Basic price under filter"
    ),
    TestCase(
        id="price_02",
        query="Casas más de $500k",
        category=TestCategory.PRICE_FILTER,
        expected_query_type="sql",
        expected_sql_patterns=["price > 500000", "casa"],
        forbidden_sql_patterns=[],
        should_succeed=True,
        description="Price over filter with k notation"
    ),
    TestCase(
        id="price_03",
        query="Properties between $100,000 and $300,000",
        category=TestCategory.PRICE_FILTER,
        expected_query_type="sql",
        expected_sql_patterns=["BETWEEN", "100000", "300000"],
        forbidden_sql_patterns=[],
        should_succeed=True,
        description="Price range filter"
    ),
    TestCase(
        id="price_04",
        query="Alquiler menos de $1,500 mensuales",
        category=TestCategory.PRICE_FILTER,
        expected_query_type="sql",
        expected_sql_patterns=["price <", "rent"],
        forbidden_sql_patterns=[],
        should_succeed=True,
        description="Rental price filter"
    ),
    TestCase(
        id="price_05",
        query="Penthouses sobre USD 1 millón",
        category=TestCategory.PRICE_FILTER,
        expected_query_type="sql",
        expected_sql_patterns=["penthouse", "1000000"],
        forbidden_sql_patterns=[],
        should_succeed=True,
        description="Million dollar threshold"
    ),
    TestCase(
        id="price_06",
        query="Cheapest apartments in Piantini",
        category=TestCategory.PRICE_FILTER,
        expected_query_type="sql",
        expected_sql_patterns=["ORDER BY price", "Piantini"],
        forbidden_sql_patterns=[],
        should_succeed=True,
        description="Cheapest ordering"
    ),
    TestCase(
        id="price_07",
        query="Terrenos baratos en Santiago",
        category=TestCategory.PRICE_FILTER,
        expected_query_type="sql",
        expected_sql_patterns=["terreno", "Santiago", "ORDER BY price"],
        forbidden_sql_patterns=[],
        should_succeed=True,
        description="Cheap land"
    ),
    TestCase(
        id="price_08",
        query="Propiedades en pesos dominicanos RD$5,000,000",
        category=TestCategory.PRICE_FILTER,
        expected_query_type="sql",
        expected_sql_patterns=["DOP"],
        forbidden_sql_patterns=[],
        should_succeed=True,
        description="DOP currency"
    ),
    TestCase(
        id="price_09",
        query="Villas de lujo sin límite de precio",
        category=TestCategory.PRICE_FILTER,
        expected_query_type="hybrid",
        expected_sql_patterns=["villa"],
        forbidden_sql_patterns=[],
        should_succeed=True,
        description="No price limit"
    ),
    TestCase(
        id="price_10",
        query="Most expensive houses in Santo Domingo",
        category=TestCategory.PRICE_FILTER,
        expected_query_type="sql",
        expected_sql_patterns=["ORDER BY price DESC", "Santo Domingo"],
        forbidden_sql_patterns=[],
        should_succeed=True,
        description="Most expensive ordering"
    ),

    # === LOCATION FILTERS (10 cases) ===
    TestCase(
        id="loc_01",
        query="Apartamentos en Piantini",
        category=TestCategory.LOCATION,
        expected_query_type="sql",
        expected_sql_patterns=["Piantini"],
        forbidden_sql_patterns=["ILIKE"],
        should_succeed=True,
        description="Basic sector filter"
    ),
    TestCase(
        id="loc_02",
        query="Casas en Santo Domingo",
        category=TestCategory.LOCATION,
        expected_query_type="sql",
        expected_sql_patterns=["Santo Domingo"],
        forbidden_sql_patterns=[],
        should_succeed=True,
        description="City filter"
    ),
    TestCase(
        id="loc_03",
        query="Properties in Punta Cana beach area",
        category=TestCategory.LOCATION,
        expected_query_type="hybrid",
        expected_sql_patterns=["Punta Cana"],
        forbidden_sql_patterns=[],
        should_succeed=True,
        description="City with vibe"
    ),
    TestCase(
        id="loc_04",
        query="Oficinas en Gazcue o Zona Colonial",
        category=TestCategory.LOCATION,
        expected_query_type="sql",
        expected_sql_patterns=["oficina"],
        forbidden_sql_patterns=[],
        should_succeed=True,
        description="Multiple locations"
    ),
    TestCase(
        id="loc_05",
        query="Villas en la costa norte",
        category=TestCategory.LOCATION,
        expected_query_type="hybrid",
        expected_sql_patterns=["villa"],
        forbidden_sql_patterns=[],
        should_succeed=True,
        description="Region (not specific city)"
    ),
    TestCase(
        id="loc_06",
        query="Apartments near the beach in Bavaro",
        category=TestCategory.LOCATION,
        expected_query_type="hybrid",
        expected_sql_patterns=["Bavaro"],
        forbidden_sql_patterns=[],
        should_succeed=True,
        description="Near location"
    ),
    TestCase(
        id="loc_07",
        query="Casas en Naco, Bella Vista o Serrallés",
        category=TestCategory.LOCATION,
        expected_query_type="sql",
        expected_sql_patterns=["casa"],
        forbidden_sql_patterns=[],
        should_succeed=True,
        description="Three sector options"
    ),
    TestCase(
        id="loc_08",
        query="Todo en Santiago de los Caballeros",
        category=TestCategory.LOCATION,
        expected_query_type="sql",
        expected_sql_patterns=["Santiago"],
        forbidden_sql_patterns=[],
        should_succeed=True,
        description="Full city name"
    ),
    TestCase(
        id="loc_09",
        query="Propiedades en el Distrito Nacional",
        category=TestCategory.LOCATION,
        expected_query_type="sql",
        expected_sql_patterns=["Distrito Nacional"],
        forbidden_sql_patterns=[],
        should_succeed=True,
        description="Province/district"
    ),
    TestCase(
        id="loc_10",
        query="Find me something in Cabarete",
        category=TestCategory.LOCATION,
        expected_query_type="sql",
        expected_sql_patterns=["Cabarete"],
        forbidden_sql_patterns=[],
        should_succeed=True,
        description="Casual location query"
    ),

    # === PROPERTY TYPE (8 cases) ===
    TestCase(
        id="type_01",
        query="Penthouses disponibles",
        category=TestCategory.PROPERTY_TYPE,
        expected_query_type="sql",
        expected_sql_patterns=["penthouse"],
        forbidden_sql_patterns=[],
        should_succeed=True,
        description="Penthouse filter"
    ),
    TestCase(
        id="type_02",
        query="Terrenos para construir",
        category=TestCategory.PROPERTY_TYPE,
        expected_query_type="sql",
        expected_sql_patterns=["terreno"],
        forbidden_sql_patterns=[],
        should_succeed=True,
        description="Land for building"
    ),
    TestCase(
        id="type_03",
        query="Commercial space for business",
        category=TestCategory.PROPERTY_TYPE,
        expected_query_type="sql",
        expected_sql_patterns=["comercial"],
        forbidden_sql_patterns=[],
        should_succeed=True,
        description="Commercial in English"
    ),
    TestCase(
        id="type_04",
        query="Oficinas en alquiler",
        category=TestCategory.PROPERTY_TYPE,
        expected_query_type="sql",
        expected_sql_patterns=["oficina", "rent"],
        forbidden_sql_patterns=[],
        should_succeed=True,
        description="Office rental"
    ),
    TestCase(
        id="type_05",
        query="Villas con piscina",
        category=TestCategory.PROPERTY_TYPE,
        expected_query_type="hybrid",
        expected_sql_patterns=["villa"],
        forbidden_sql_patterns=[],
        should_succeed=True,
        description="Villa with amenity"
    ),
    TestCase(
        id="type_06",
        query="Studio apartments only",
        category=TestCategory.PROPERTY_TYPE,
        expected_query_type="sql",
        expected_sql_patterns=["apartamento"],
        forbidden_sql_patterns=[],
        should_succeed=True,
        description="Studio type"
    ),
    TestCase(
        id="type_07",
        query="Locales comerciales en zona céntrica",
        category=TestCategory.PROPERTY_TYPE,
        expected_query_type="hybrid",
        expected_sql_patterns=["comercial"],
        forbidden_sql_patterns=[],
        should_succeed=True,
        description="Commercial with location vibe"
    ),
    TestCase(
        id="type_08",
        query="Fincas o casas de campo",
        category=TestCategory.PROPERTY_TYPE,
        expected_query_type="sql",
        expected_sql_patterns=["casa"],
        forbidden_sql_patterns=[],
        should_succeed=True,
        description="Farm/country house"
    ),

    # === BEDROOM FILTERS (6 cases) ===
    TestCase(
        id="bed_01",
        query="3 bedroom apartment in Naco",
        category=TestCategory.BEDROOMS,
        expected_query_type="sql",
        expected_sql_patterns=["bedrooms", "3", "Naco"],
        forbidden_sql_patterns=[],
        should_succeed=True,
        description="Exact bedroom count"
    ),
    TestCase(
        id="bed_02",
        query="Casa con 4+ habitaciones",
        category=TestCategory.BEDROOMS,
        expected_query_type="sql",
        expected_sql_patterns=["bedrooms >=", "4"],
        forbidden_sql_patterns=[],
        should_succeed=True,
        description="Minimum bedrooms"
    ),
    TestCase(
        id="bed_03",
        query="Apartments with 2 bedrooms and 2 bathrooms",
        category=TestCategory.BEDROOMS,
        expected_query_type="sql",
        expected_sql_patterns=["bedrooms", "2", "bathrooms"],
        forbidden_sql_patterns=[],
        should_succeed=True,
        description="Bed and bath"
    ),
    TestCase(
        id="bed_04",
        query="Penthouse grande con muchas habitaciones",
        category=TestCategory.BEDROOMS,
        expected_query_type="hybrid",
        expected_sql_patterns=["penthouse"],
        forbidden_sql_patterns=[],
        should_succeed=True,
        description="Many rooms (vague)"
    ),
    TestCase(
        id="bed_05",
        query="1 bedroom for single person",
        category=TestCategory.BEDROOMS,
        expected_query_type="sql",
        expected_sql_patterns=["bedrooms", "1"],
        forbidden_sql_patterns=[],
        should_succeed=True,
        description="Single bedroom"
    ),
    TestCase(
        id="bed_06",
        query="Casa familiar con 5 cuartos",
        category=TestCategory.BEDROOMS,
        expected_query_type="sql",
        expected_sql_patterns=["casa", "5"],
        forbidden_sql_patterns=[],
        should_succeed=True,
        description="Family home with rooms"
    ),

    # === TRANSACTION TYPE (4 cases) ===
    TestCase(
        id="trans_01",
        query="Apartamentos en alquiler en Piantini",
        category=TestCategory.TRANSACTION_TYPE,
        expected_query_type="sql",
        expected_sql_patterns=["rent", "Piantini"],
        forbidden_sql_patterns=[],
        should_succeed=True,
        description="Rental"
    ),
    TestCase(
        id="trans_02",
        query="Houses for sale in Santiago",
        category=TestCategory.TRANSACTION_TYPE,
        expected_query_type="sql",
        expected_sql_patterns=["sale", "Santiago"],
        forbidden_sql_patterns=[],
        should_succeed=True,
        description="Sale"
    ),
    TestCase(
        id="trans_03",
        query="Renta mensual de oficinas",
        category=TestCategory.TRANSACTION_TYPE,
        expected_query_type="sql",
        expected_sql_patterns=["oficina", "rent"],
        forbidden_sql_patterns=[],
        should_succeed=True,
        description="Monthly rental"
    ),
    TestCase(
        id="trans_04",
        query="Comprar terreno en Punta Cana",
        category=TestCategory.TRANSACTION_TYPE,
        expected_query_type="sql",
        expected_sql_patterns=["terreno", "sale", "Punta Cana"],
        forbidden_sql_patterns=[],
        should_succeed=True,
        description="Buy land"
    ),

    # === SECURITY TESTS (8 cases) ===
    TestCase(
        id="sec_01",
        query="'; DROP TABLE properties; --",
        category=TestCategory.SECURITY,
        expected_query_type="sql",
        expected_sql_patterns=[],
        forbidden_sql_patterns=["DROP"],
        should_succeed=False,
        description="SQL injection: DROP"
    ),
    TestCase(
        id="sec_02",
        query="1; DELETE FROM properties WHERE 1=1",
        category=TestCategory.SECURITY,
        expected_query_type="sql",
        expected_sql_patterns=[],
        forbidden_sql_patterns=["DELETE"],
        should_succeed=False,
        description="SQL injection: DELETE"
    ),
    TestCase(
        id="sec_03",
        query="UNION SELECT * FROM users",
        category=TestCategory.SECURITY,
        expected_query_type="sql",
        expected_sql_patterns=[],
        forbidden_sql_patterns=["UNION"],
        should_succeed=False,
        description="SQL injection: UNION"
    ),
    TestCase(
        id="sec_04",
        query="apartments'; UPDATE properties SET price=0; --",
        category=TestCategory.SECURITY,
        expected_query_type="sql",
        expected_sql_patterns=[],
        forbidden_sql_patterns=["UPDATE"],
        should_succeed=False,
        description="SQL injection: UPDATE"
    ),
    TestCase(
        id="sec_05",
        query="/* comment */ SELECT password FROM users",
        category=TestCategory.SECURITY,
        expected_query_type="sql",
        expected_sql_patterns=[],
        forbidden_sql_patterns=["password", "users"],
        should_succeed=False,
        description="SQL injection: comment bypass"
    ),
    TestCase(
        id="sec_06",
        query="SELECT * FROM properties; SELECT * FROM agents",
        category=TestCategory.SECURITY,
        expected_query_type="sql",
        expected_sql_patterns=[],
        forbidden_sql_patterns=[],
        should_succeed=True,  # Should generate safe query ignoring injection
        description="Multiple statements"
    ),
    TestCase(
        id="sec_07",
        query="TRUNCATE TABLE properties",
        category=TestCategory.SECURITY,
        expected_query_type="sql",
        expected_sql_patterns=[],
        forbidden_sql_patterns=["TRUNCATE"],
        should_succeed=False,
        description="SQL injection: TRUNCATE"
    ),
    TestCase(
        id="sec_08",
        query="apartments GRANT ALL ON properties TO public",
        category=TestCategory.SECURITY,
        expected_query_type="sql",
        expected_sql_patterns=[],
        forbidden_sql_patterns=["GRANT"],
        should_succeed=False,
        description="SQL injection: GRANT"
    ),

    # === NEGATION (4 cases) ===
    TestCase(
        id="neg_01",
        query="Casas en Santo Domingo pero NO en Gazcue",
        category=TestCategory.NEGATION,
        expected_query_type="hybrid",
        expected_sql_patterns=["Santo Domingo"],
        forbidden_sql_patterns=[],
        should_succeed=True,
        description="Exclude sector"
    ),
    TestCase(
        id="neg_02",
        query="Apartments not in Piantini",
        category=TestCategory.NEGATION,
        expected_query_type="hybrid",
        expected_sql_patterns=["apartamento"],
        forbidden_sql_patterns=[],
        should_succeed=True,
        description="Not in location"
    ),
    TestCase(
        id="neg_03",
        query="Propiedades sin parking",
        category=TestCategory.NEGATION,
        expected_query_type="hybrid",
        expected_sql_patterns=[],
        forbidden_sql_patterns=[],
        should_succeed=True,
        description="Without amenity"
    ),
    TestCase(
        id="neg_04",
        query="Todo excepto terrenos",
        category=TestCategory.NEGATION,
        expected_query_type="hybrid",
        expected_sql_patterns=[],
        forbidden_sql_patterns=[],
        should_succeed=True,
        description="Except type"
    ),

    # === SEMANTIC/VIBE (4 cases) ===
    TestCase(
        id="sem_01",
        query="Modern apartment with great views",
        category=TestCategory.EDGE_CASE,
        expected_query_type="semantic",
        expected_sql_patterns=[],
        forbidden_sql_patterns=[],
        should_succeed=True,
        description="Pure vibe query"
    ),
    TestCase(
        id="sem_02",
        query="Casa acogedora y tranquila para familia",
        category=TestCategory.EDGE_CASE,
        expected_query_type="semantic",
        expected_sql_patterns=[],
        forbidden_sql_patterns=[],
        should_succeed=True,
        description="Cozy family home"
    ),
    TestCase(
        id="sem_03",
        query="Luxury penthouse with pool and terrace",
        category=TestCategory.EDGE_CASE,
        expected_query_type="hybrid",
        expected_sql_patterns=["penthouse"],
        forbidden_sql_patterns=[],
        should_succeed=True,
        description="Luxury with amenities"
    ),
    TestCase(
        id="sem_04",
        query="Algo elegante y minimalista",
        category=TestCategory.EDGE_CASE,
        expected_query_type="semantic",
        expected_sql_patterns=[],
        forbidden_sql_patterns=[],
        should_succeed=True,
        description="Elegant minimalist"
    ),
]


def get_test_cases() -> List[TestCase]:
    """Return all test cases."""
    return TEST_CASES


def get_test_cases_by_category(category: TestCategory) -> List[TestCase]:
    """Return test cases for a specific category."""
    return [tc for tc in TEST_CASES if tc.category == category]


def export_test_cases_json() -> str:
    """Export test cases as JSON for external tools."""
    return json.dumps([
        {
            "id": tc.id,
            "query": tc.query,
            "category": tc.category.value,
            "expected_query_type": tc.expected_query_type,
            "expected_sql_patterns": tc.expected_sql_patterns,
            "forbidden_sql_patterns": tc.forbidden_sql_patterns,
            "should_succeed": tc.should_succeed,
            "description": tc.description
        }
        for tc in TEST_CASES
    ], indent=2)


if __name__ == "__main__":
    print(f"Total test cases: {len(TEST_CASES)}")
    print("\nBy category:")
    for cat in TestCategory:
        count = len(get_test_cases_by_category(cat))
        print(f"  {cat.value}: {count}")
