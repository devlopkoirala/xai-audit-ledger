#!/usr/bin/env python3
"""
Benchmark suite for XAI Audit Ledger.

Measures:
- IPFS store/retrieve latency (P50, P95, P99)
- Blockchain record/verify latency
- End-to-end inference + audit pipeline latency
- Blockchain gas cost (via REPORT_GAS=true in hardhat)

Results are saved as CSV and JSON in results/
"""

import csv
import hashlib
import json
import logging
import os
import sys
import time
import uuid
from pathlib import Path
from typing import Any, Dict, List

import numpy as np

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger("benchmark")

REPO_ROOT = Path(__file__).resolve().parents[2]
RESULTS_DIR = REPO_ROOT / "results"
RESULTS_DIR.mkdir(parents=True, exist_ok=True)

API_BASE_URL = os.getenv("API_BASE_URL", "http://localhost:8000/api/v1")

SAMPLE_FEATURES = {
    "age": 35.0,
    "income": 75000.0,
    "loan_amount": 15000.0,
    "loan_duration_months": 36.0,
    "credit_score": 720.0,
    "num_existing_loans": 1.0,
    "employment_years": 8.0,
    "debt_to_income_ratio": 0.25,
    "has_default_history": 0.0,
    "savings_balance": 20000.0,
}


def percentiles(data: List[float]) -> Dict[str, float]:
    """Compute P50, P95, P99 latency metrics."""
    arr = np.array(data)
    return {
        "min_ms": float(np.min(arr)),
        "max_ms": float(np.max(arr)),
        "mean_ms": float(np.mean(arr)),
        "p50_ms": float(np.percentile(arr, 50)),
        "p95_ms": float(np.percentile(arr, 95)),
        "p99_ms": float(np.percentile(arr, 99)),
        "std_ms": float(np.std(arr)),
    }


def benchmark_ipfs(n_runs: int = 500) -> Dict[str, Any]:
    """Benchmark IPFS store and retrieve latency."""
    sys.path.insert(0, str(Path(__file__).parent.parent))
    from backend.ipfs_client.client import IPFSClient

    client = IPFSClient()
    store_times = []
    retrieve_times = []
    errors = 0

    logger.info("Benchmarking IPFS (%d runs)...", n_runs)
    for i in range(n_runs):
        payload = {
            "inference_id": str(uuid.uuid4()),
            "prediction": i % 2,
            "shap_values": {"age": float(i) * 0.01},
            "timestamp": time.time(),
        }
        try:
            t0 = time.perf_counter()
            cid = client.store(payload)
            store_ms = (time.perf_counter() - t0) * 1000
            store_times.append(store_ms)

            t1 = time.perf_counter()
            client.retrieve(cid)
            retrieve_ms = (time.perf_counter() - t1) * 1000
            retrieve_times.append(retrieve_ms)
        except Exception as exc:
            logger.warning("IPFS run %d failed: %s", i, exc)
            errors += 1

    results = {
        "component": "ipfs",
        "n_runs": n_runs,
        "errors": errors,
        "store": percentiles(store_times) if store_times else {},
        "retrieve": percentiles(retrieve_times) if retrieve_times else {},
    }
    logger.info("IPFS store P50=%.2fms P95=%.2fms P99=%.2fms",
                results["store"].get("p50_ms", 0),
                results["store"].get("p95_ms", 0),
                results["store"].get("p99_ms", 0))
    return results


def benchmark_blockchain(n_runs: int = 100) -> Dict[str, Any]:
    """Benchmark blockchain record and verify latency."""
    sys.path.insert(0, str(Path(__file__).parent.parent))
    from backend.web3_client.client import BlockchainClient

    client = BlockchainClient()
    record_times = []
    verify_times = []
    errors = 0

    logger.info("Benchmarking blockchain (%d runs)...", n_runs)
    for i in range(n_runs):
        inference_id = str(uuid.uuid4())
        cid = "Qm" + hashlib.sha256(inference_id.encode()).hexdigest()[:44]
        payload_hash = hashlib.sha256(f"payload-{i}".encode()).hexdigest()

        try:
            t0 = time.perf_counter()
            client.record_explanation(inference_id, cid, payload_hash)
            record_ms = (time.perf_counter() - t0) * 1000
            record_times.append(record_ms)

            payload = {"data": f"payload-{i}"}
            t1 = time.perf_counter()
            client.verify_integrity(inference_id, payload)
            verify_ms = (time.perf_counter() - t1) * 1000
            verify_times.append(verify_ms)
        except Exception as exc:
            logger.warning("Blockchain run %d failed: %s", i, exc)
            errors += 1

    results = {
        "component": "blockchain",
        "n_runs": n_runs,
        "errors": errors,
        "record": percentiles(record_times) if record_times else {},
        "verify": percentiles(verify_times) if verify_times else {},
    }
    logger.info("Blockchain record P50=%.2fms P95=%.2fms",
                results["record"].get("p50_ms", 0),
                results["record"].get("p95_ms", 0))
    return results


def benchmark_end_to_end(n_runs: int = 500) -> Dict[str, Any]:
    """Benchmark full pipeline: infer → IPFS → blockchain."""
    sys.path.insert(0, str(Path(__file__).parent.parent))
    from backend.ml.pipeline import MLPipeline
    from backend.xai.explainer import SHAPExplainer
    from backend.ipfs_client.client import IPFSClient
    from backend.web3_client.client import BlockchainClient

    pipeline  = MLPipeline()
    explainer = SHAPExplainer(pipeline.model, pipeline.feature_names)
    ipfs      = IPFSClient()
    blockchain = BlockchainClient()

    # Build base feature set from the pipeline's own feature names
    base_features = {f: 1.0 for f in pipeline.feature_names}
    first_key     = pipeline.feature_names[0]

    e2e_times   = []
    ml_times    = []
    shap_times  = []
    ipfs_times  = []
    chain_times = []
    errors      = 0

    logger.info("Benchmarking end-to-end pipeline (%d runs)...", n_runs)
    for i in range(n_runs):
        features = {**base_features, first_key: float(i)}
        try:
            t_start = time.perf_counter()

            t0 = time.perf_counter()
            prediction, proba = pipeline.predict(features)
            ml_times.append((time.perf_counter() - t0) * 1000)

            t1 = time.perf_counter()
            shap_values = explainer.explain(features)
            shap_times.append((time.perf_counter() - t1) * 1000)

            payload = pipeline.build_audit_payload(
                features=features,
                prediction=prediction,
                proba=proba,
                shap_values=shap_values,
                uploader_address="0xBenchmark",
            )

            t2 = time.perf_counter()
            cid = ipfs.store(payload)
            ipfs_times.append((time.perf_counter() - t2) * 1000)

            t3 = time.perf_counter()
            blockchain.record_explanation(
                payload["inference_id"], cid, payload["payload_hash"],
                model_version=payload.get("model_version", "1.0.0"),
                model_hash=payload.get("model_hash", "0" * 64),
                explainer_version=payload.get("explainer_version", "shap-0.45.0"),
            )
            chain_times.append((time.perf_counter() - t3) * 1000)

            e2e_times.append((time.perf_counter() - t_start) * 1000)
        except Exception as exc:
            logger.warning("E2E run %d failed: %s", i, exc)
            errors += 1

    results = {
        "component": "end_to_end",
        "n_runs": n_runs,
        "errors": errors,
        "e2e": percentiles(e2e_times) if e2e_times else {},
        "ml_inference": percentiles(ml_times) if ml_times else {},
        "shap": percentiles(shap_times) if shap_times else {},
        "ipfs_store": percentiles(ipfs_times) if ipfs_times else {},
        "blockchain_record": percentiles(chain_times) if chain_times else {},
    }
    logger.info("E2E P50=%.2fms P95=%.2fms P99=%.2fms",
                results["e2e"].get("p50_ms", 0),
                results["e2e"].get("p95_ms", 0),
                results["e2e"].get("p99_ms", 0))
    return results


def benchmark_integrity_500(n_runs: int = 500) -> Dict[str, Any]:
    """
    Phase 4 DoD: 500 consecutive inferences with ZERO integrity failures.
    SHA-256 hash of uploaded payload must equal hash of retrieved payload.
    """
    sys.path.insert(0, str(Path(__file__).parent.parent))
    from backend.ipfs_client.client import IPFSClient

    client  = IPFSClient()
    errors  = 0
    n_valid = 0

    logger.info("Running 500-run IPFS integrity test...")
    for i in range(n_runs):
        payload = {
            "inference_id": str(uuid.uuid4()),
            "prediction": i % 2,
            "shap_values": {"age": float(i) * 0.01, "income": float(i) * 0.5},
            "timestamp": time.time(),
            "model_version": "1.0.0",
        }
        try:
            import hashlib, json
            original_bytes  = json.dumps(payload, sort_keys=True).encode()
            original_hash   = hashlib.sha256(original_bytes).hexdigest()

            cid             = client.store(payload)
            retrieved       = client.retrieve(cid)
            retrieved_bytes = json.dumps(retrieved, sort_keys=True).encode()
            retrieved_hash  = hashlib.sha256(retrieved_bytes).hexdigest()

            if original_hash == retrieved_hash:
                n_valid += 1
            else:
                errors += 1
                logger.error("INTEGRITY FAILURE at run %d: hash mismatch", i)
        except Exception as exc:
            errors += 1
            logger.warning("Integrity run %d failed: %s", i, exc)

    result = {
        "component":    "ipfs_integrity",
        "n_runs":       n_runs,
        "n_valid":      n_valid,
        "errors":       errors,
        "integrity_rate": n_valid / n_runs,
        "dod_passed":   errors == 0,
    }
    if errors == 0:
        logger.info("✓ INTEGRITY DoD PASSED: 500/500 runs with zero failures")
    else:
        logger.error("✗ INTEGRITY DoD FAILED: %d/%d failures", errors, n_runs)
    return result


def benchmark_baseline(n_runs: int = 500) -> Dict[str, Any]:
    """
    Baseline: model inference alone (no IPFS, no blockchain, no SDN).
    Required for RQ1/RQ3 comparisons — every metric needs a baseline.
    """
    sys.path.insert(0, str(Path(__file__).parent.parent))
    from backend.ml.pipeline import MLPipeline
    from backend.xai.explainer import SHAPExplainer

    pipeline  = MLPipeline()
    explainer = SHAPExplainer(pipeline.model, pipeline.feature_names)
    ml_times  = []
    shap_times = []
    errors    = 0

    # Build a valid sample using the pipeline's own feature names
    base_features = {f: 1.0 for f in pipeline.feature_names}

    logger.info("Benchmarking baseline (ML + SHAP only, %d runs)...", n_runs)
    for i in range(n_runs):
        features = {**base_features}
        # Vary first numeric feature slightly so inputs are not all identical
        first_key = pipeline.feature_names[0]
        features[first_key] = float(i)
        try:
            t0 = time.perf_counter()
            pipeline.predict(features)
            ml_times.append((time.perf_counter() - t0) * 1000)

            t1 = time.perf_counter()
            explainer.explain(features)
            shap_times.append((time.perf_counter() - t1) * 1000)
        except Exception as exc:
            logger.warning("Baseline run %d failed: %s", i, exc)
            errors += 1

    result = {
        "component":    "baseline_ml_shap",
        "n_runs":       n_runs,
        "errors":       errors,
        "ml_inference": percentiles(ml_times) if ml_times else {},
        "shap":         percentiles(shap_times) if shap_times else {},
    }
    logger.info(
        "Baseline ML P50=%.2fms  SHAP P50=%.2fms",
        result["ml_inference"].get("p50_ms", 0),
        result["shap"].get("p50_ms", 0),
    )
    return result


def save_results(results: List[Dict[str, Any]], dataset_tag: str = "ieee_cis"):
    """Save benchmark results to JSON and CSV."""
    timestamp = time.strftime("%Y%m%d_%H%M%S")

    # JSON
    json_path = RESULTS_DIR / f"benchmark_{dataset_tag}_{timestamp}.json"
    with open(json_path, "w") as f:
        json.dump(results, f, indent=2)
    logger.info("Results saved: %s", json_path)

    # Flat CSV
    csv_path = RESULTS_DIR / f"benchmark_{dataset_tag}_{timestamp}.csv"
    rows = []
    for r in results:
        component = r["component"]
        for metric_group, metrics in r.items():
            if isinstance(metrics, dict) and "p50_ms" in metrics:
                for stat, val in metrics.items():
                    rows.append({
                        "component": component,
                        "metric_group": metric_group,
                        "stat": stat,
                        "value_ms": val,
                    })
    if rows:
        with open(csv_path, "w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=rows[0].keys())
            writer.writeheader()
            writer.writerows(rows)
        logger.info("CSV saved: %s", csv_path)


def main():
    import argparse
    parser = argparse.ArgumentParser(description="XAI Audit Ledger Benchmark Suite")
    parser.add_argument("--dataset", choices=["ieee_cis", "sgc"], default="ieee_cis",
                        help="Dataset/model to benchmark (default: ieee_cis)")
    parser.add_argument("--n", type=int, default=500,
                        help="Number of runs per benchmark (default: 500)")
    parser.add_argument("--skip-ipfs", action="store_true",
                        help="Skip IPFS benchmarks (useful for offline testing)")
    parser.add_argument("--skip-blockchain", action="store_true",
                        help="Skip blockchain benchmarks")
    args = parser.parse_args()

    # Set environment for model switching
    if args.dataset == "sgc":
        os.environ["ACTIVE_DATASET"] = "sgc"
        logger.info("=== Benchmarking with South German Credit model ===")
    else:
        os.environ["ACTIVE_DATASET"] = "ieee_cis"
        logger.info("=== Benchmarking with IEEE-CIS Fraud Detection model ===")

    results = []
    results.append(benchmark_baseline(n_runs=args.n))

    if not args.skip_ipfs:
        results.append(benchmark_ipfs(n_runs=args.n))
        results.append(benchmark_integrity_500(n_runs=args.n))

    if not args.skip_blockchain:
        results.append(benchmark_blockchain(n_runs=min(args.n, 100)))

    if not args.skip_ipfs and not args.skip_blockchain:
        results.append(benchmark_end_to_end(n_runs=args.n))

    save_results(results, dataset_tag=args.dataset)

    print(f"\n=== Benchmark Summary ({args.dataset}, n={args.n}) ===")
    for r in results:
        print(f"\n[{r['component']}]  n={r['n_runs']}  errors={r['errors']}")
        for k, v in r.items():
            if isinstance(v, dict) and "p50_ms" in v:
                print(f"  {k}: P50={v['p50_ms']:.2f}ms  P95={v['p95_ms']:.2f}ms  P99={v['p99_ms']:.2f}ms")
        if "integrity_rate" in r:
            print(f"  integrity_rate={r['integrity_rate']:.4f}  dod_passed={r['dod_passed']}")


if __name__ == "__main__":
    main()
