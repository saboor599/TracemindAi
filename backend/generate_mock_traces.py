import json
import random
import uuid
from datetime import datetime, timedelta

# Services in our call chain:
# gateway -> order-service -> payment-service
#                          -> inventory-service

def generate_trace(trace_type="normal", timestamp=None):
    if timestamp is None:
        timestamp = datetime.now()
        
    trace_id = str(uuid.uuid4())
    spans = []
    
    # Generate unique span IDs
    gw_span_id = str(uuid.uuid4())
    order_span_id = str(uuid.uuid4())
    payment_span_id = str(uuid.uuid4())
    inventory_span_id = str(uuid.uuid4())
    
    # Base latencies in milliseconds
    gw_base = random.uniform(5, 10)
    order_base = random.uniform(10, 20)
    payment_base = random.uniform(50, 80)
    inventory_base = random.uniform(15, 30)
    
    status_gw = "OK"
    status_order = "OK"
    status_payment = "OK"
    status_inventory = "OK"
    err_msg = ""
    
    # Apply failure scenario characteristics
    if trace_type == "normal":
        pass
    elif trace_type == "db_error":
        status_order = "ERROR"
        status_gw = "ERROR"
        err_msg = "Database connection timeout: pool exhausted"
        payment_base = 0
        inventory_base = 0
    elif trace_type == "payment_latency_outlier":
        payment_base = random.uniform(1500, 2500)
    elif trace_type == "inventory_drift":
        pass

    # Calculate actual durations (child duration adds to parent duration)
    p_dur = payment_base
    i_dur = inventory_base
    o_dur = order_base + p_dur + i_dur
    g_dur = gw_base + o_dur
    
    # 1. Gateway Span (Root - no parent)
    spans.append({
        "trace_id": trace_id,
        "span_id": gw_span_id,
        "parent_span_id": None,
        "service_name": "gateway",
        "operation_name": "POST /checkout",
        "start_time": timestamp.isoformat(),
        "duration_ms": round(g_dur, 2),
        "status": status_gw,
        "error_message": err_msg if status_gw == "ERROR" else ""
    })
    
    # 2. Order Service Span (Child of Gateway)
    spans.append({
        "trace_id": trace_id,
        "span_id": order_span_id,
        "parent_span_id": gw_span_id,
        "service_name": "order-service",
        "operation_name": "CreateOrder",
        "start_time": (timestamp + timedelta(milliseconds=gw_base)).isoformat(),
        "duration_ms": round(o_dur, 2),
        "status": status_order,
        "error_message": err_msg if status_order == "ERROR" else ""
    })
    
    if payment_base > 0:
        # 3. Payment Service Span (Child of Order)
        spans.append({
            "trace_id": trace_id,
            "span_id": payment_span_id,
            "parent_span_id": order_span_id,
            "service_name": "payment-service",
            "operation_name": "ProcessPayment",
            "start_time": (timestamp + timedelta(milliseconds=gw_base + order_base)).isoformat(),
            "duration_ms": round(p_dur, 2),
            "status": status_payment,
            "error_message": ""
        })
        
    if inventory_base > 0:
        # 4. Inventory Service Span (Child of Order)
        spans.append({
            "trace_id": trace_id,
            "span_id": inventory_span_id,
            "parent_span_id": order_span_id,
            "service_name": "inventory-service",
            "operation_name": "DeductStock",
            "start_time": (timestamp + timedelta(milliseconds=gw_base + order_base + p_dur)).isoformat(),
            "duration_ms": round(i_dur, 2),
            "status": status_inventory,
            "error_message": ""
        })
        
    return spans

def generate_dataset(num_traces=200):
    traces = []
    start_time = datetime.now() - timedelta(hours=2)
    
    for i in range(num_traces):
        current_time = start_time + timedelta(seconds=i * 30)
        rand_val = random.random()
        #Normal trace (85% probability) 
        if rand_val < 0.85:
            trace_type = "normal"
        #DB error trace (7% probability)
        elif rand_val < 0.92:
            trace_type = "db_error"
        #Payment latency outlier trace (8% probability)
        else:
            trace_type = "payment_latency_outlier"
            
        trace = generate_trace(trace_type, current_time)
        
        # Inject gradual inventory service latency drift (memory leak)
        if trace_type == "normal" and i > num_traces * 0.7:
            drift_factor = (i - num_traces * 0.7) * 4.0
            for span in trace:
                if span["service_name"] == "inventory-service":
                    span["duration_ms"] += round(drift_factor, 2)
                if span["service_name"] == "order-service":
                    span["duration_ms"] += round(drift_factor, 2)
                if span["service_name"] == "gateway":
                    span["duration_ms"] += round(drift_factor, 2)
                    
        traces.extend(trace)
        
    return traces

if __name__ == "__main__":
    import os
    print("Generating mock distributed trace spans...")
    dataset = generate_dataset(300)
    
    script_dir = os.path.dirname(os.path.abspath(__file__))
    output_path = os.path.join(script_dir, "mock_traces.json")
    with open(output_path, "w") as f:
        json.dump(dataset, f, indent=2)
        
    print(f"Success! Saved {len(dataset)} spans to {output_path}")
