import sys
sys.path.insert(0, '.')
from services.rag.synthesizer import run_rag_query
import warnings
warnings.filterwarnings('ignore')

query = 'Apartamentos en Piantini bajo 300000 dolares'
print(f'Testing query: {query}\n')

result = run_rag_query(query)

print(f'Strategy: {result["strategy"]["query_type"]}')
print(f'Results: {result["total_results"]} properties found')
print(f'Latency: {result["latency_ms"]:.0f}ms\n')

if result['results']:
    print('Top 3 properties:')
    for i, prop in enumerate(result['results'][:3], 1):
        title = prop.get('title', 'N/A')[:40]
        price = prop.get('price', 0)
        beds = prop.get('bedrooms', '?')
        city = prop.get('city', 'N/A')
        print(f'  {i}. ${price:,.0f} | {beds}bd | {city}')
        print(f'     {title}...')
