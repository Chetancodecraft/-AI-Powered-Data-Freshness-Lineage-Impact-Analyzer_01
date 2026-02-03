#!/bin/bash
# Test Real-Time Auto-Registration Feature

echo "🧪 Testing Real-Time Auto-Registration"
echo "========================================"
echo ""

# Test 1: New Asset (should auto-register)
echo "Test 1: Sending event for NEW asset (should auto-register)..."
curl -X POST http://localhost:8000/events/job-run \
  -H "Content-Type: application/json" \
  -d '{
    "event_id": "test-auto-reg-001",
    "asset_external_id": "new_pipeline_auto_discovered",
    "asset_name": "New Pipeline Auto Discovered",
    "asset_type": "PIPELINE",
    "event_type": "RUN_END",
    "source_system": "DATABRICKS",
    "event_time": "2026-02-03T00:00:00Z",
    "status": "SUCCESS",
    "schema_version": "1.1.0"
  }'

echo -e "\n\n"

# Test 2: Existing Asset (should use existing)
echo "Test 2: Sending event for SAME asset again (should use existing)..."
curl -X POST http://localhost:8000/events/job-run \
  -H "Content-Type: application/json" \
  -d '{
    "event_id": "test-auto-reg-002",
    "asset_external_id": "new_pipeline_auto_discovered",
    "asset_name": "New Pipeline Auto Discovered",
    "asset_type": "PIPELINE",
    "event_type": "RUN_END",
    "source_system": "DATABRICKS",
    "event_time": "2026-02-03T01:00:00Z",
    "status": "SUCCESS",
    "schema_version": "1.1.0"
  }'

echo -e "\n\n"

# Test 3: Verify asset was created in database
echo "Test 3: Verifying asset was created in database..."
echo "SELECT external_id, name, type, criticality FROM assets WHERE external_id = 'new_pipeline_auto_discovered';" | sqlite3 /Users/mchetan/Desktop/tech_demo_solution/lineage-platform/lineage_platform.db

echo -e "\n\n✅ Tests complete!"
