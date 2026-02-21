"""
Query RAG System - Interactive testing of the RAG pipeline.

Usage:
    # Interactive mode
    python query_rag.py

    # Single query
    python query_rag.py "Modern apartment in Piantini under $200k"

    # Test multiple queries
    python query_rag.py --test
"""

import sys
sys.path.insert(0, '.')

import argparse
from services.rag.synthesizer import run_rag_query
import json


def format_property(prop, index):
    """Format a property for display."""
    price_str = f"${prop.get('price', 0):,.0f} {prop.get('price_currency', 'USD')}"
    location = f"{prop.get('sector', 'N/A')}, {prop.get('city', 'N/A')}"
    beds_baths = f"{prop.get('bedrooms', 'N/A')}bd/{prop.get('bathrooms', 'N/A')}ba"
    title = prop.get('title', 'N/A')[:60]

    return f"  [{index+1}] {title}\n      {price_str} | {beds_baths} | {location}"


def query_interactive():
    """Interactive query mode."""
    print("=" * 70)
    print("RAG SYSTEM - INTERACTIVE MODE")
    print("=" * 70)
    print("\nEnter queries (or 'quit' to exit):")
    print("Examples:")
    print("  - Apartamentos en Piantini bajo $200k")
    print("  - Modern 3 bedroom house in Santo Domingo")
    print("  - Luxury penthouse with ocean views")
    print()

    while True:
        try:
            query = input("\nQuery > ").strip()

            if not query:
                continue

            if query.lower() in ['quit', 'exit', 'q']:
                print("\nGoodbye!")
                break

            print("\nSearching...")
            result = run_rag_query(query)

            print("\n" + "=" * 70)
            print("RESULTS")
            print("=" * 70)

            print(f"\nStrategy: {result['strategy']['query_type']}")
            print(f"Handlers: {', '.join(result['strategy']['handlers'])}")
            print(f"Results: {result['total_results']} properties found")
            print(f"Latency: {result['latency_ms']:.0f}ms")

            if result['response']:
                print(f"\nSummary:")
                print(f"  {result['response']}")

            if result['results']:
                print(f"\nTop {min(5, len(result['results']))} Properties:")
                for i, prop in enumerate(result['results'][:5]):
                    print(format_property(prop, i))
            else:
                print("\nNo properties found matching your criteria.")

            # Statistics
            stats = result.get('statistics', {})
            if stats.get('min_price'):
                print(f"\nPrice Range: ${stats['min_price']:,.0f} - ${stats['max_price']:,.0f}")

        except KeyboardInterrupt:
            print("\n\nGoodbye!")
            break
        except Exception as e:
            print(f"\n[ERROR] Query failed: {e}")


def query_single(query_text):
    """Execute a single query."""
    print("=" * 70)
    print("RAG SYSTEM - SINGLE QUERY")
    print("=" * 70)
    print(f"\nQuery: {query_text}")
    print("\nSearching...")

    result = run_rag_query(query_text)

    print("\n" + "=" * 70)
    print("RESULTS")
    print("=" * 70)

    print(f"\nStrategy: {result['strategy']['query_type']}")
    print(f"Handlers: {', '.join(result['strategy']['handlers'])}")
    print(f"SQL Results: {result['sql_count']}")
    print(f"Vector Results: {result['vector_count']}")
    print(f"Total (merged): {result['total_results']}")
    print(f"Latency: {result['latency_ms']:.0f}ms")

    if result['response']:
        print(f"\nSummary:")
        print(f"  {result['response']}")

    if result['results']:
        print(f"\nTop {min(10, len(result['results']))} Properties:")
        for i, prop in enumerate(result['results'][:10]):
            print(format_property(prop, i))
    else:
        print("\nNo properties found matching your criteria.")

    # Statistics
    stats = result.get('statistics', {})
    if stats.get('min_price'):
        print(f"\nPrice Range: ${stats['min_price']:,.0f} - ${stats['max_price']:,.0f}")
        if stats.get('avg_price'):
            print(f"Average Price: ${stats['avg_price']:,.0f}")

    if stats.get('top_locations'):
        print(f"\nTop Locations:")
        for loc, count in stats['top_locations'][:5]:
            print(f"  - {loc}: {count} properties")

    return result


def query_test():
    """Test multiple predefined queries."""
    test_queries = [
        "Apartamentos en Piantini bajo $200,000",
        "3 bedroom house in Santo Domingo",
        "Luxury penthouse with ocean views",
        "Modern apartment with pool",
        "Investment properties in Bella Vista",
    ]

    print("=" * 70)
    print("RAG SYSTEM - TEST MODE")
    print("=" * 70)
    print(f"\nTesting {len(test_queries)} queries...")

    results = []

    for i, query in enumerate(test_queries, 1):
        print(f"\n[{i}/{len(test_queries)}] Testing: {query}")
        print("-" * 70)

        try:
            result = run_rag_query(query)

            print(f"  Strategy: {result['strategy']['query_type']}")
            print(f"  Results: {result['total_results']}")
            print(f"  Latency: {result['latency_ms']:.0f}ms")

            if result['results']:
                print(f"  Sample: {result['results'][0].get('title', 'N/A')[:50]}...")

            results.append({
                'query': query,
                'type': result['strategy']['query_type'],
                'count': result['total_results'],
                'latency': result['latency_ms']
            })

        except Exception as e:
            print(f"  [ERROR] {e}")
            results.append({
                'query': query,
                'error': str(e)
            })

    # Summary
    print("\n" + "=" * 70)
    print("TEST SUMMARY")
    print("=" * 70)

    for r in results:
        if 'error' in r:
            print(f"\n[FAIL] {r['query']}")
            print(f"  Error: {r['error']}")
        else:
            print(f"\n[PASS] {r['query']}")
            print(f"  Type: {r['type']} | Results: {r['count']} | Latency: {r['latency']:.0f}ms")

    avg_latency = sum(r.get('latency', 0) for r in results if 'latency' in r) / len(results)
    print(f"\nAverage Latency: {avg_latency:.0f}ms")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Query the RAG system",
        formatter_class=argparse.RawDescriptionHelpFormatter
    )

    parser.add_argument(
        "query",
        nargs="?",
        help="Single query to execute"
    )

    parser.add_argument(
        "--test",
        action="store_true",
        help="Run test mode with predefined queries"
    )

    parser.add_argument(
        "--json",
        action="store_true",
        help="Output results as JSON"
    )

    args = parser.parse_args()

    if args.test:
        query_test()
    elif args.query:
        result = query_single(args.query)
        if args.json:
            print("\n" + "=" * 70)
            print("JSON OUTPUT")
            print("=" * 70)
            print(json.dumps(result, indent=2, default=str))
    else:
        query_interactive()
