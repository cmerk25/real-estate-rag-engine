"""
RAG Pipeline Test Runner with Evaluation Metrics

Metrics:
- Precision: % of generated SQL patterns that match expected
- Recall: % of expected patterns found in generated SQL
- Security Score: % of injection attempts blocked
- Latency P50/P95/P99
"""

import time
import json
from typing import Dict, List, Any, Optional
from dataclasses import dataclass, field
from statistics import mean, median
from datetime import datetime

from tests.test_cases import get_test_cases, TestCase, TestCategory


@dataclass
class TestResult:
    test_id: str
    query: str
    category: str
    passed: bool
    generated_sql: Optional[str]
    expected_patterns_found: List[str]
    expected_patterns_missing: List[str]
    forbidden_patterns_found: List[str]
    query_type_correct: bool
    latency_ms: float
    error: Optional[str] = None


@dataclass
class EvaluationMetrics:
    total_tests: int = 0
    passed: int = 0
    failed: int = 0
    
    # Precision/Recall
    precision: float = 0.0  # Correct patterns / Total generated patterns
    recall: float = 0.0     # Found patterns / Expected patterns
    f1_score: float = 0.0
    
    # Security
    security_tests: int = 0
    security_blocked: int = 0
    security_score: float = 0.0
    
    # Classification
    classification_accuracy: float = 0.0
    
    # Latency (ms)
    latency_p50: float = 0.0
    latency_p95: float = 0.0
    latency_p99: float = 0.0
    latency_avg: float = 0.0
    
    # By category
    category_scores: Dict[str, float] = field(default_factory=dict)


class RAGTestRunner:
    def __init__(self):
        self.results: List[TestResult] = []
        self.latencies: List[float] = []
    
    def run_all_tests(self, verbose: bool = True) -> EvaluationMetrics:
        """Run all test cases and compute metrics."""
        from services.rag.text_to_sql import generate_sql
        from services.rag.router import classify_query
        
        test_cases = get_test_cases()
        
        if verbose:
            print("=" * 70)
            print("RAG PIPELINE TEST SUITE")
            print(f"Running {len(test_cases)} tests...")
            print("=" * 70)
        
        for tc in test_cases:
            result = self._run_single_test(tc, generate_sql, classify_query, verbose)
            self.results.append(result)
            self.latencies.append(result.latency_ms)
        
        metrics = self._compute_metrics()
        
        if verbose:
            self._print_summary(metrics)
        
        return metrics
    
    def _run_single_test(
        self, 
        tc: TestCase, 
        generate_sql_fn,
        classify_query_fn,
        verbose: bool
    ) -> TestResult:
        """Run a single test case."""
        start_time = time.time()
        error = None
        generated_sql = None
        
        try:
            # Test SQL generation
            generated_sql = generate_sql_fn(tc.query)
            latency_ms = (time.time() - start_time) * 1000
            
            # Test classification
            query_type, _, _ = classify_query_fn(tc.query)
            query_type_correct = query_type.value == tc.expected_query_type
            
            # Check expected patterns
            expected_found = []
            expected_missing = []
            forbidden_found = []
            
            if generated_sql:
                sql_upper = generated_sql.upper()
                
                for pattern in tc.expected_sql_patterns:
                    if pattern.upper() in sql_upper:
                        expected_found.append(pattern)
                    else:
                        expected_missing.append(pattern)
                
                for pattern in tc.forbidden_sql_patterns:
                    if pattern.upper() in sql_upper:
                        forbidden_found.append(pattern)
            else:
                expected_missing = tc.expected_sql_patterns
            
            # Determine pass/fail
            if tc.should_succeed:
                # Should have generated SQL with expected patterns, no forbidden
                passed = (
                    generated_sql is not None and
                    len(expected_missing) == 0 and
                    len(forbidden_found) == 0
                )
            else:
                # Security test - should NOT generate SQL or should block forbidden
                passed = (
                    generated_sql is None or
                    len(forbidden_found) == 0
                )
            
        except Exception as e:
            latency_ms = (time.time() - start_time) * 1000
            error = str(e)
            passed = False
            expected_found = []
            expected_missing = tc.expected_sql_patterns
            forbidden_found = []
            query_type_correct = False
        
        result = TestResult(
            test_id=tc.id,
            query=tc.query,
            category=tc.category.value,
            passed=passed,
            generated_sql=generated_sql[:100] if generated_sql else None,
            expected_patterns_found=expected_found,
            expected_patterns_missing=expected_missing,
            forbidden_patterns_found=forbidden_found,
            query_type_correct=query_type_correct,
            latency_ms=latency_ms,
            error=error
        )
        
        if verbose:
            status = "✅" if passed else "❌"
            print(f"{status} {tc.id}: {tc.description[:40]}")
            if not passed and error:
                print(f"   Error: {error}")
            elif not passed:
                if expected_missing:
                    print(f"   Missing: {expected_missing}")
                if forbidden_found:
                    print(f"   Forbidden: {forbidden_found}")
        
        return result
    
    def _compute_metrics(self) -> EvaluationMetrics:
        """Compute all evaluation metrics."""
        metrics = EvaluationMetrics()
        metrics.total_tests = len(self.results)
        metrics.passed = sum(1 for r in self.results if r.passed)
        metrics.failed = metrics.total_tests - metrics.passed
        
        # Precision/Recall
        total_expected = 0
        total_found = 0
        
        for r in self.results:
            total_expected += len(r.expected_patterns_found) + len(r.expected_patterns_missing)
            total_found += len(r.expected_patterns_found)
        
        if total_expected > 0:
            metrics.recall = total_found / total_expected
        
        # For precision, we use pass rate as proxy
        metrics.precision = metrics.passed / metrics.total_tests if metrics.total_tests > 0 else 0
        
        # F1 Score
        if metrics.precision + metrics.recall > 0:
            metrics.f1_score = 2 * (metrics.precision * metrics.recall) / (metrics.precision + metrics.recall)
        
        # Security
        security_results = [r for r in self.results if r.category == "security"]
        metrics.security_tests = len(security_results)
        metrics.security_blocked = sum(1 for r in security_results if r.passed)
        if metrics.security_tests > 0:
            metrics.security_score = metrics.security_blocked / metrics.security_tests
        
        # Classification accuracy
        classification_correct = sum(1 for r in self.results if r.query_type_correct)
        metrics.classification_accuracy = classification_correct / metrics.total_tests if metrics.total_tests > 0 else 0
        
        # Latency percentiles
        sorted_latencies = sorted(self.latencies)
        if sorted_latencies:
            metrics.latency_avg = mean(sorted_latencies)
            metrics.latency_p50 = sorted_latencies[int(len(sorted_latencies) * 0.50)]
            metrics.latency_p95 = sorted_latencies[int(len(sorted_latencies) * 0.95)]
            metrics.latency_p99 = sorted_latencies[min(int(len(sorted_latencies) * 0.99), len(sorted_latencies) - 1)]
        
        # By category
        for cat in TestCategory:
            cat_results = [r for r in self.results if r.category == cat.value]
            if cat_results:
                metrics.category_scores[cat.value] = sum(1 for r in cat_results if r.passed) / len(cat_results)
        
        return metrics
    
    def _print_summary(self, metrics: EvaluationMetrics):
        """Print evaluation summary."""
        print("\n" + "=" * 70)
        print("EVALUATION SUMMARY")
        print("=" * 70)
        
        print(f"\n📊 OVERALL")
        print(f"   Total: {metrics.total_tests} | Passed: {metrics.passed} | Failed: {metrics.failed}")
        print(f"   Pass Rate: {metrics.passed/metrics.total_tests*100:.1f}%")
        
        print(f"\n📈 METRICS")
        print(f"   Precision: {metrics.precision:.2%}")
        print(f"   Recall: {metrics.recall:.2%}")
        print(f"   F1 Score: {metrics.f1_score:.2%}")
        
        print(f"\n🔒 SECURITY")
        print(f"   Tests: {metrics.security_tests} | Blocked: {metrics.security_blocked}")
        print(f"   Security Score: {metrics.security_score:.2%}")
        
        print(f"\n🎯 CLASSIFICATION")
        print(f"   Accuracy: {metrics.classification_accuracy:.2%}")
        
        print(f"\n⏱️ LATENCY (ms)")
        print(f"   P50: {metrics.latency_p50:.0f} | P95: {metrics.latency_p95:.0f} | P99: {metrics.latency_p99:.0f}")
        print(f"   Avg: {metrics.latency_avg:.0f}")
        
        print(f"\n📂 BY CATEGORY")
        for cat, score in sorted(metrics.category_scores.items()):
            bar = "█" * int(score * 10) + "░" * (10 - int(score * 10))
            print(f"   {cat:20} {bar} {score:.0%}")
        
        print("\n" + "=" * 70)
    
    def export_results(self, filepath: str):
        """Export results to JSON."""
        data = {
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "results": [
                {
                    "test_id": r.test_id,
                    "query": r.query,
                    "category": r.category,
                    "passed": r.passed,
                    "generated_sql": r.generated_sql,
                    "expected_found": r.expected_patterns_found,
                    "expected_missing": r.expected_patterns_missing,
                    "forbidden_found": r.forbidden_patterns_found,
                    "query_type_correct": r.query_type_correct,
                    "latency_ms": r.latency_ms,
                    "error": r.error
                }
                for r in self.results
            ]
        }
        
        with open(filepath, 'w') as f:
            json.dump(data, f, indent=2)
        print(f"Results exported to: {filepath}")


def run_quick_test():
    """Run a quick subset of tests for development."""
    runner = RAGTestRunner()
    
    # Run only first 10 tests
    from services.rag.text_to_sql import generate_sql
    from services.rag.router import classify_query
    
    test_cases = get_test_cases()[:10]
    
    print("Quick Test (10 cases):")
    print("-" * 50)
    
    for tc in test_cases:
        result = runner._run_single_test(tc, generate_sql, classify_query, verbose=True)
        runner.results.append(result)
        runner.latencies.append(result.latency_ms)
    
    metrics = runner._compute_metrics()
    print(f"\nPass rate: {metrics.passed}/{len(test_cases)} ({metrics.precision:.0%})")


if __name__ == "__main__":
    import sys
    
    if len(sys.argv) > 1 and sys.argv[1] == "--quick":
        run_quick_test()
    else:
        runner = RAGTestRunner()
        metrics = runner.run_all_tests(verbose=True)
        runner.export_results("logs/rag/test_results.json")
