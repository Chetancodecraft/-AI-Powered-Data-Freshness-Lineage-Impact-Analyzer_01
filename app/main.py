"""
SLA Control Plane API - FastAPI Application Entrypoint

This module initializes the FastAPI application, registers routers,
and performs startup validation (database, configuration, cloud connectivity).

The application is stateless and safe for horizontal scaling.
"""
from fastapi import FastAPI
from app.api import events, ops, alerts
from app.db.base import Base
from app.db.session import engine
from app.core.config import validate_config
from app.core.cloud_clients import CloudClients

# Initialize database tables
Base.metadata.create_all(bind=engine)

# Create FastAPI application
app = FastAPI(
    title="SLA Control Plane",
    description="Real-time SLA monitoring and alerting for data pipelines",
    version="1.0.0"
)

# Validate configuration and cloud connectivity on startup
validate_config()
CloudClients.verify_connections()

# Register API routers
app.include_router(events.router, tags=["Events"])
app.include_router(ops.router, tags=["Operations"])
app.include_router(alerts.router, tags=["Alerts"])

@app.get("/health", tags=["Health"])
def health_check():
    """Health check endpoint for load balancers and monitoring systems."""
    return {"status": "ok"}
