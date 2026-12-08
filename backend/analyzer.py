import os
import json
import numpy as np
import pandas as pd
import networkx as nx
from sklearn.ensemble import IsolationForest
from collections import defaultdict
from datetime import datetime

class TraceMindAnalyzer:
    def __init__(self, data_path: str):
        self.data_path = data_path
        self.spans = []
        self.traces = defaultdict(list)
        self.models = {}  # Isolation Forest models per service
        self.load_data()
        self.train_anomaly_models()

    def load_data(self):
        """Loads and indexes traces from the JSON dataset."""
        if not os.path.exists(self.data_path):
            raise FileNotFoundError(f"Trace dataset not found at {self.data_path}")
            
        with open(self.data_path, "r") as f:
            self.spans = json.load(f)
            
        # Group spans by trace_id
        self.traces = defaultdict(list)
        for span in self.spans:
            self.traces[span["trace_id"]].append(span)

    def calculate_self_durations(self):
        """
        Calculates the self-duration of each span (total duration minus the sum
        of its immediate children's durations). This isolates where the slowness 
        actually happened in the call chain.
        """
        span_lookup = {span["span_id"]: span for span in self.spans}
        children_mapping = defaultdict(list)
        
        for span in self.spans:
            if span["parent_span_id"]:
                children_mapping[span["parent_span_id"]].append(span["span_id"])
                
        self_durations = {}
        for span in self.spans:
            sid = span["span_id"]
            total_dur = span["duration_ms"]
            children_dur = sum(span_lookup[child_id]["duration_ms"] for child_id in children_mapping[sid] if child_id in span_lookup)
            self_durations[sid] = max(0.0, total_dur - children_dur)
            
        return self_durations

    def train_anomaly_models(self):
        """
        Trains an Isolation Forest model for each service based on historical self-durations.
        This allows the system to identify statistical latency outliers.
        """
        self_durs = self.calculate_self_durations()
        service_data = defaultdict(list)
        
        for span in self.spans:
            service = span["service_name"]
            # Train only on spans that are part of normal/successful transactions to establish baseline
            if span["status"] == "OK":
                service_data[service].append(self_durs[span["span_id"]])
                
        for service, durations in service_data.items():
            if len(durations) >= 5:  # Need minimum samples to fit
                X = np.array(durations).reshape(-1, 1)
                # contamination=0.05 assumes 5% of historical baseline could be outliers
                clf = IsolationForest(contamination=0.05, random_state=42)
                clf.fit(X)
                self.models[service] = clf

    def detect_span_anomaly(self, service_name: str, self_duration: float) -> bool:
        """Uses the trained Isolation Forest to check if a self-duration is anomalous."""
        if service_name not in self.models:
            return False
        
        pred = self.models[service_name].predict([[self_duration]])
        return pred[0] == -1  # -1 indicates an outlier/anomaly

    def detect_temporal_drift(self, service_name: str, trace_timestamp: str) -> bool:
        """
        Detects if a service is experiencing gradual temporal latency drift (e.g. memory leak).
        Calculates if there is a statistically significant upward slope in latency over time.
        """
        # Find all historical spans for this service before the current trace timestamp
        historical_spans = [
            s for s in self.spans 
            if s["service_name"] == service_name and s["start_time"] <= trace_timestamp and s["status"] == "OK"
        ]
        if len(historical_spans) < 15:
            return False
            
        # Sort by timestamp
        historical_spans.sort(key=lambda x: x["start_time"])
        
        # Take the last 15 self-durations
        self_durs = self.calculate_self_durations()
        recent_durations = [self_durs[s["span_id"]] for s in historical_spans[-15:]]
        
        # Calculate slope using simple linear regression (y = mx + c)
        x = np.arange(len(recent_durations))
        y = np.array(recent_durations)
        
        slope, _ = np.polyfit(x, y, 1)
        
        # If latency is increasing by more than 1.0ms per trace on average over the last 15 traces,
        # and the current duration is higher than the historical median, flag it.
        median_dur = np.median([self_durs[s["span_id"]] for s in historical_spans])
        current_dur = recent_durations[-1]
        
        return slope > 1.0 and current_dur > (median_dur * 1.5)

    def analyze_trace(self, trace_id: str):
        """
        Performs Root Cause Analysis (RCA) on a specific trace:
        1. Builds a dependency tree.
        2. Detects error nodes.
        3. Runs Isolation Forest anomaly detection on each node's self-duration.
        4. Traverses the graph backward to locate the root cause.
        """
        spans = self.traces.get(trace_id, [])
        if not spans:
            return {"error": "Trace ID not found"}

        # Calculate self-durations for this trace
        children_durations = defaultdict(float)
        for span in spans:
            if span["parent_span_id"]:
                children_durations[span["parent_span_id"]] += span["duration_ms"]

        trace_spans = []
        root_span = None
        
        # Build directed graph
        G = nx.DiGraph()
        
        for span in spans:
            sid = span["span_id"]
            parent_id = span["parent_span_id"]
            service = span["service_name"]
            
            self_dur = max(0.0, span["duration_ms"] - children_durations[sid])
            is_anomaly = self.detect_span_anomaly(service, self_dur)
            is_drift = self.detect_temporal_drift(service, span["start_time"])
            
            # If temporal drift is detected, classify as anomaly
            if is_drift:
                is_anomaly = True
                
            is_error = span["status"] == "ERROR"
            
            span_data = {
                **span,
                "self_duration_ms": round(self_dur, 2),
                "is_anomaly": is_anomaly,
                "is_drift": is_drift,
                "is_error": is_error
            }
            
            trace_spans.append(span_data)
            G.add_node(sid, **span_data)
            
            if parent_id:
                G.add_edge(parent_id, sid)
            else:
                root_span = span_data

        # Walk graph to perform Root Cause Analysis
        root_cause_node = None
        rca_reason = ""
        confidence = 0.0
        
        if root_span:
            # 1. Check for hard errors first (status == ERROR)
            error_nodes = [n for n, d in G.nodes(data=True) if d.get("is_error")]
            if error_nodes:
                # Find the deepest node in the call chain that has an error
                # We do this by checking which error node has no children that also have errors
                deepest_error = None
                for node in error_nodes:
                    descendants = nx.descendants(G, node)
                    descendant_errors = [d for d in descendants if G.nodes[d].get("is_error")]
                    if not descendant_errors:
                        deepest_error = node
                        break
                        
                if deepest_error:
                    node_data = G.nodes[deepest_error]
                    root_cause_node = node_data
                    rca_reason = f"Exception/Error thrown in service: {node_data['error_message'] or 'Unspecified internal server error'}"
                    confidence = 1.0
            
            # 2. If no hard errors, check for latency anomalies (Isolation Forest)
            if not root_cause_node:
                anomalous_nodes = [n for n, d in G.nodes(data=True) if d.get("is_anomaly")]
                if anomalous_nodes:
                    # Find the deepest service call that is slow (which causes cascading slowness upstream)
                    deepest_anomaly = None
                    for node in anomalous_nodes:
                        descendants = nx.descendants(G, node)
                        descendant_anomalies = [d for d in descendants if G.nodes[d].get("is_anomaly")]
                        if not descendant_anomalies:
                            deepest_anomaly = node
                            break
                            
                    if deepest_anomaly:
                        node_data = G.nodes[deepest_anomaly]
                        root_cause_node = node_data
                        rca_reason = f"Service self-latency ({node_data['self_duration_ms']}ms) exceeded historical baseline outlier threshold."
                        confidence = 0.90
                    else:
                        # Fallback if anomalies are circular/complex
                        root_cause_node = G.nodes[anomalous_nodes[0]]
                        rca_reason = "Statistical latency anomaly detected in service."
                        confidence = 0.70

        # Construct call tree for frontend rendering
        def build_tree_node(node_id):
            node_data = G.nodes[node_id]
            children = list(G.successors(node_id))
            return {
                "span_id": node_id,
                "service_name": node_data["service_name"],
                "operation_name": node_data["operation_name"],
                "start_time": node_data["start_time"],
                "duration_ms": node_data["duration_ms"],
                "self_duration_ms": node_data["self_duration_ms"],
                "status": node_data["status"],
                "is_anomaly": node_data["is_anomaly"],
                "is_error": node_data["is_error"],
                "error_message": node_data.get("error_message", ""),
                "children": [build_tree_node(child_id) for child_id in children]
            }

        tree_structure = build_tree_node(root_span["span_id"]) if root_span else None

        return {
            "trace_id": trace_id,
            "root_cause": {
                "service_name": root_cause_node["service_name"] if root_cause_node else "None",
                "operation_name": root_cause_node["operation_name"] if root_cause_node else "None",
                "reason": rca_reason if root_cause_node else "All services operating within normal bounds.",
                "confidence": confidence,
                "remediation": self.get_remediation_suggestion(root_cause_node) if root_cause_node else "No action required."
            },
            "call_tree": tree_structure
        }

    def get_remediation_suggestion(self, node_data) -> str:
        """Generates automated remediation steps based on error type or service."""
        service = node_data["service_name"]
        
        if node_data["is_error"]:
            err_msg = node_data.get("error_message", "").lower()
            if "timeout" in err_msg or "connection" in err_msg:
                return f"Check network configuration / database connection pool capacity for {service}."
            return f"Inspect application logs for {service} to debug exception details."
            
        if node_data["is_anomaly"]:
            return f"Service {service} is experiencing high self-latency. Check for CPU bottlenecks, memory pressure, or resource leaks."
            
        return "Inspect system health dashboards."
