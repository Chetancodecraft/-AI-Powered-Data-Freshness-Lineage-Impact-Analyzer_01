curl -X POST "http://127.0.0.1:8001/events/job-run" \
-H "Content-Type: application/json" \
-d '{
    "schema_version": "1.0.0",
    "event_id": "evt-new-001",
    "asset_external_id": "adls://gold/sales/fact_orders",
    "asset_name": "Fact Orders",
    "asset_type": "DATASET",
    "event_type": "JOB_STATUS",
    "status": "COMPLETED",
    "source_system": "DATABRICKS",
    "event_time": "2023-10-27T10:00:00Z",
    "observed_upstreams": [
        {
            "asset_external_id": "adls://silver/sales/orders",
            "asset_name": "Silver Orders",
            "system_type": "ADLS"
        }
    ],
    "metadata": {
        "rows": 100
    }
}'
