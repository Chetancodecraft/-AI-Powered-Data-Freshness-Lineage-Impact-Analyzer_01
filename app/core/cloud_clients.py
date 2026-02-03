"""
CRITICAL: OFFLINE DISCOVERY UTILITIES ONLY

This module provides cloud SDK clients for OPTIONAL offline enrichment.
These clients are NOT required for Control Plane correctness.

Usage:
- Metadata registry population (one-time setup)
- Deep-drill debugging (manual investigation)
- Discovery CLI (offline tool)

NEVER use these clients in:
- SLA evaluation
- Impact analysis
- RCA decision-making
- Alert dispatch

Control Plane operates on immutable events only.
"""
import os
import sys
import logging
import traceback
from azure.identity import DefaultAzureCredential
from azure.mgmt.datafactory import DataFactoryManagementClient
from databricks.sdk import WorkspaceClient
from app.core.config import settings

# 1. Configure SDK Logging
# Azure Logging
azure_logger = logging.getLogger("azure")
azure_logger.setLevel(logging.DEBUG)

# Databricks Logging (handled via WorkspaceClient config)

logger = logging.getLogger("cloud_clients")

class CloudClients:
    _adf_client = None
    _dbx_client = None

    @classmethod
    def get_adf_client(cls):
        """
        Returns a singleton instance of the DataFactoryManagementClient.
        """
        if cls._adf_client is None:
            val = str(settings.AZURE_SUBSCRIPTION_ID or "").lower()
            placeholders = ["your_sub_here", "none", "null", "unregistered"]
            
            if val and not any(p in val for p in placeholders):
                try:
                    credential = DefaultAzureCredential()
                    # Enable detailed logging for ADF Client
                    cls._adf_client = DataFactoryManagementClient(
                        credential, 
                        settings.AZURE_SUBSCRIPTION_ID,
                        logging_enable=True
                    )
                    logger.info("✅ Azure ADF Client initialized successfully with diagnostics.")
                except Exception as e:
                    logger.error("❌ Failed to initialize Azure ADF Client.")
                    traceback.print_exc()
            else:
                logger.warning("⚠️ AZURE_SUBSCRIPTION_ID missing or placeholder. ADF client will fallback to MOCK mode.")
        return cls._adf_client

    @classmethod
    def get_dbx_client(cls):
        """
        Returns a singleton instance of the Databricks WorkspaceClient.
        """
        if cls._dbx_client is None:
            host = str(settings.DATABRICKS_HOST or "").lower()
            token = str(settings.DATABRICKS_TOKEN or "").lower()
            placeholders = ["xxx", "your_host", "your_token", "none", "null"]
            
            if host and token and not any(p in host for p in placeholders) and not any(p in token for p in placeholders):
                try:
                    # Databricks SDK logging is handled via standard logging
                    cls._dbx_client = WorkspaceClient(
                        host=settings.DATABRICKS_HOST,
                        token=settings.DATABRICKS_TOKEN
                    )
                    logger.info("✅ Databricks Client initialized successfully.")
                except Exception as e:
                    logger.error("❌ Failed to initialize Databricks Client.")
                    traceback.print_exc()
            else:
                logger.warning("⚠️ Databricks credentials missing or placeholders. Client will fallback to MOCK mode.")
        return cls._dbx_client

    @classmethod
    def verify_connections(cls):
        """
        Performs connectivity 'soft-calls' to verify auth at startup.
        """
        print("\n🔍 --- CLOUD CONNECTIVITY VERIFICATION ---")
        
        # 1. Verify ADF
        adf_client = cls.get_adf_client()
        if adf_client:
            print("📡 Testing Azure ADF Connectivity...")
            try:
                # Soft call: List first few factories
                list(adf_client.factories.list())[:1]
                print("✅ Azure Auth Success: Data Factory access verified.")
            except Exception:
                print("❌ Azure Auth Failure: Failed to list factories.")
                traceback.print_exc()
        
        # 2. Verify Databricks
        dbx_client = cls.get_dbx_client()
        if dbx_client:
            print("📡 Testing Databricks Connectivity...")
            try:
                # Soft call: List clusters
                dbx_client.clusters.list()
                print("✅ Databricks Auth Success: Workspace access verified.")
            except Exception:
                print("❌ Databricks Auth Failure: Failed to list clusters.")
                traceback.print_exc()
        
        print("--- END CONNECTIVITY VERIFICATION ---\n")
