import os
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Dict, Any, Optional
from backend.analyzer import TraceMindAnalyzer

app = FastAPI(title="TraceMind AI API", version="1.0.0")

# Enable CORS so our React frontend can query the APIs
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Determine the dataset location (defaults to mock_traces.json located right next to main.py)
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_DATA_PATH = os.path.join(BASE_DIR, "mock_traces.json")
DATA_PATH = os.getenv("TRACEMIND_DATA_PATH", DEFAULT_DATA_PATH)

# Global analyzer instance
analyzer = None

@app.on_event("startup")
def startup_event():
    global analyzer
    print(f"Initializing TraceMind Analyzer with data from: {DATA_PATH}")
    try:
        analyzer = TraceMindAnalyzer(DATA_PATH)
        print("TraceMind Analyzer successfully initialized!")
    except Exception as e:
        print(f"Error initializing analyzer: {e}")
        # If the default path fails, search for the file in local folders as a fallback
        fallbacks = ["mock_traces.json", "backend/mock_traces.json", "../mock_traces.json"]
        for f_path in fallbacks:
            if os.path.exists(f_path):
                print(f"Found fallback dataset at: {f_path}")
                analyzer = TraceMindAnalyzer(f_path)
                break
        if not analyzer:
            print("Fatal Error: Could not locate mock_traces.json dataset.")

@app.get("/api/health")
def health():
    return {"status": "healthy", "dataset_loaded": analyzer is not None}

@app.get("/api/traces")
def get_traces() -> List[Dict[str, Any]]:
    """Returns a summarized list of all execution traces."""
    if not analyzer:
        raise HTTPException(status_code=500, detail="Analyzer not initialized")
        
    summary_list = []
    
    for trace_id, spans in analyzer.traces.items():
        # Find root span (gateway)
        root = next((s for s in spans if s["parent_span_id"] is None), None)
        if not root:
            continue
            
        # Run brief analysis to classify the trace status
        analysis = analyzer.analyze_trace(trace_id)
        rc = analysis.get("root_cause", {})
        
        status = "Success"
        if any(s["status"] == "ERROR" for s in spans):
            status = "Error"
        elif rc.get("service_name") != "None":
            status = "Anomaly"
            
        summary_list.append({
            "trace_id": trace_id,
            "timestamp": root["start_time"],
            "operation_name": root["operation_name"],
            "duration_ms": root["duration_ms"],
            "status": status,
            "root_cause_service": rc.get("service_name", "None"),
            "root_cause_reason": rc.get("reason", "")
        })
        
    # Sort traces by timestamp descending (newest first)
    summary_list.sort(key=lambda x: x["timestamp"], reverse=True)
    return summary_list

@app.get("/api/traces/{trace_id}/rca")
def get_trace_rca(trace_id: str) -> Dict[str, Any]:
    """Returns the dependency call tree and AI root cause report for a trace."""
    if not analyzer:
        raise HTTPException(status_code=500, detail="Analyzer not initialized")
        
    analysis = analyzer.analyze_trace(trace_id)
    if "error" in analysis:
        raise HTTPException(status_code=404, detail=analysis["error"])
        
    return analysis

@app.get("/api/stats")
def get_stats() -> Dict[str, Any]:
    """Computes aggregate health and error statistics for the dashboard charts."""
    if not analyzer:
        raise HTTPException(status_code=500, detail="Analyzer not initialized")
        
    total_traces = len(analyzer.traces)
    error_count = 0
    anomaly_count = 0
    success_count = 0
    
    service_latencies = {}
    service_error_rates = {}
    
    for trace_id in analyzer.traces.keys():
        analysis = analyzer.analyze_trace(trace_id)
        rc = analysis.get("root_cause", {})
        
        # Check trace overall status
        spans = analyzer.traces[trace_id]
        if any(s["status"] == "ERROR" for s in spans):
            error_count += 1
        elif rc.get("service_name") != "None":
            anomaly_count += 1
        else:
            success_count += 1
            
    # Calculate avg self-latency per service
    self_durs = analyzer.calculate_self_durations()
    service_dur_totals = {}
    service_dur_counts = {}
    
    for span in analyzer.spans:
        srv = span["service_name"]
        sid = span["span_id"]
        
        service_dur_totals[srv] = service_dur_totals.get(srv, 0.0) + self_durs[sid]
        service_dur_counts[srv] = service_dur_counts.get(srv, 0) + 1
        
    avg_latencies = {
        srv: round(service_dur_totals[srv] / service_dur_counts[srv], 2)
        for srv in service_dur_totals
    }

    # Identify degraded services
    degraded_services = []
    for srv, avg in avg_latencies.items():
        if srv == "payment-service" and avg > 200:  # Payment normal is ~65, but slow is 2000
            degraded_services.append({"service": srv, "status": "Degraded", "issue": "Latency Outliers Detected"})
        elif srv == "inventory-service" and avg > 100:  # Normal ~20, drift causes slowdown
            degraded_services.append({"service": srv, "status": "Degraded", "issue": "Slow Memory Leak Drift"})
        elif srv == "order-service" and error_count > total_traces * 0.05:
            degraded_services.append({"service": srv, "status": "Error State", "issue": "High Connection Failures"})

    return {
        "summary": {
            "total_traces": total_traces,
            "success_rate": round((success_count / total_traces) * 100, 2) if total_traces > 0 else 100,
            "error_rate": round((error_count / total_traces) * 100, 2) if total_traces > 0 else 0,
            "anomaly_rate": round((anomaly_count / total_traces) * 100, 2) if total_traces > 0 else 0,
        },
        "service_avg_latencies": avg_latencies,
        "degraded_services": degraded_services
    }

if __name__ == "__main__":
    import uvicorn
    # Start the server on port 8000
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
