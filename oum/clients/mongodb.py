"""
MongoDB Client for Video Pipeline
===================================
Handles storage and retrieval of pipeline run metadata.

This module provides a MongoDB client for persisting pipeline run data,
enabling history tracking, analytics, and retrieval of past runs.

Usage:
    # As a module
    from oum.clients.mongodb import get_db_client
    db = get_db_client()
    db.connect()
    db.save_pipeline_run({"status": "success", ...})
    
    # As CLI
    python db_client.py              # List recent runs
    python db_client.py --limit 5    # Limit results
    python db_client.py --id <id>    # Get specific run

Environment Variables:
    MONGODB_URI       - MongoDB connection string (default: mongodb://localhost:27017)
    MONGODB_DATABASE  - Database name (default: video_pipeline)

Collections:
    pipeline_runs - Stores all pipeline execution metadata
"""

import os
from datetime import datetime, timezone
from typing import Optional, List, Dict, Any

try:
    from pymongo import MongoClient
    from pymongo.errors import ConnectionFailure, ServerSelectionTimeoutError
except ModuleNotFoundError:  # pragma: no cover - depends on local environment
    MongoClient = None

    class ConnectionFailure(Exception):
        """Fallback placeholder when pymongo is not installed."""

    class ServerSelectionTimeoutError(Exception):
        """Fallback placeholder when pymongo is not installed."""


# ============================================================================
# MongoDB Client Class
# ============================================================================

class MongoDBClient:
    """
    MongoDB client for storing and retrieving pipeline run data.
    
    This class handles connection management, CRUD operations for pipeline
    runs, and provides a clean interface for the rest of the application.
    
    Attributes:
        uri: MongoDB connection string
        database_name: Name of the database to use
    """
    
    def __init__(
        self,
        uri: Optional[str] = None,
        database: Optional[str] = None
    ):
        """
        Initialize MongoDB client with connection parameters.
        
        Args:
            uri: MongoDB connection string. Falls back to MONGODB_URI env var,
                 then to localhost:27017 as default.
            database: Database name. Falls back to MONGODB_DATABASE env var,
                      then to "video_pipeline" as default.
        """
        # Connection settings with fallback defaults
        self.uri = uri or os.environ.get("MONGODB_URI", "mongodb://localhost:27017")
        self.database_name = database or os.environ.get("MONGODB_DATABASE", "video_pipeline")
        
        # Private connection state
        self._client: Optional[MongoClient] = None
        self._db = None
    
    # ------------------------------------------------------------------------
    # Connection Management
    # ------------------------------------------------------------------------
    
    def connect(self) -> bool:
        """
        Establish connection to MongoDB server.
        
        Creates a new MongoClient and tests the connection with a ping.
        The connection timeout is set to 5 seconds to fail fast if
        MongoDB is not available.
        
        Returns:
            True if connection successful, False otherwise.
        """
        if MongoClient is None:
            print("MongoDB support unavailable: install pymongo to enable DB logging.")
            return False

        try:
            # Create client with 5-second timeout
            self._client = MongoClient(self.uri, serverSelectionTimeoutMS=5000)
            
            # Test connection by pinging the server
            self._client.admin.command('ping')
            
            # Get reference to our database
            self._db = self._client[self.database_name]
            return True
            
        except (ConnectionFailure, ServerSelectionTimeoutError) as e:
            print(f"MongoDB connection failed: {e}")
            return False
    
    def close(self) -> None:
        """
        Close the MongoDB connection and cleanup resources.
        
        Should be called when done with database operations to free
        up connection resources.
        """
        if self._client:
            self._client.close()
            self._client = None
            self._db = None
    
    @property
    def is_connected(self) -> bool:
        """
        Check if currently connected to MongoDB.
        
        Performs a ping to verify the connection is still alive.
        
        Returns:
            True if connected and responsive, False otherwise.
        """
        if not self._client:
            return False
        try:
            self._client.admin.command('ping')
            return True
        except Exception:
            return False
    
    # ------------------------------------------------------------------------
    # CRUD Operations for Pipeline Runs
    # ------------------------------------------------------------------------
    
    def save_pipeline_run(self, run_data: Dict[str, Any]) -> Optional[str]:
        """
        Save a pipeline run record to the database.
        
        Automatically adds created_at and updated_at timestamps to the
        document before insertion.
        
        Args:
            run_data: Dictionary containing pipeline run data. Typically includes:
                - status: 'success', 'failed', etc.
                - variants: List of variant result dicts
                - child_name: Name of the child
                - movie: Movie file path
                - script_preview: First 200 chars of the script
        
        Returns:
            Inserted document ID as string, or None if insertion failed.
        """
        # Auto-connect if not connected
        if self._db is None:
            if not self.connect():
                return None
        
        # Add metadata timestamps
        document = {
            **run_data,
            "created_at": datetime.now(timezone.utc),
            "updated_at": datetime.now(timezone.utc)
        }
        
        try:
            # Insert into pipeline_runs collection
            result = self._db.pipeline_runs.insert_one(document)
            return str(result.inserted_id)
        except Exception as e:
            print(f"Failed to save pipeline run: {e}")
            return None
    
    def get_pipeline_runs(
        self,
        limit: int = 10,
        status: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        Retrieve pipeline runs from the database.
        
        Returns runs sorted by creation date (newest first).
        
        Args:
            limit: Maximum number of runs to return. Default is 10.
            status: Optional filter by status (e.g., 'success', 'failed').
        
        Returns:
            List of pipeline run documents. Each document has its _id
            converted to string for JSON serialization compatibility.
        """
        # Auto-connect if not connected
        if self._db is None:
            if not self.connect():
                return []
        
        # Build query with optional status filter
        query = {}
        if status:
            query["status"] = status
        
        try:
            # Query with sort and limit
            cursor = self._db.pipeline_runs.find(query).sort("created_at", -1).limit(limit)
            
            # Convert cursor to list, stringify ObjectIds
            runs = []
            for doc in cursor:
                doc["_id"] = str(doc["_id"])  # Convert ObjectId to string
                runs.append(doc)
            return runs
            
        except Exception as e:
            print(f"Failed to retrieve pipeline runs: {e}")
            return []
    
    def get_run_by_id(self, run_id: str) -> Optional[Dict[str, Any]]:
        """
        Get a specific pipeline run by its MongoDB document ID.
        
        Args:
            run_id: The document ID string (from a previous save or listing).
        
        Returns:
            Pipeline run document with _id as string, or None if not found.
        """
        # Auto-connect if not connected
        if self._db is None:
            if not self.connect():
                return None
        
        try:
            # Import ObjectId for querying by _id
            from bson import ObjectId
            
            # Find the document
            doc = self._db.pipeline_runs.find_one({"_id": ObjectId(run_id)})
            
            # Convert ObjectId to string if found
            if doc:
                doc["_id"] = str(doc["_id"])
            return doc
            
        except Exception as e:
            print(f"Failed to retrieve run {run_id}: {e}")
            return None


# ============================================================================
# Singleton Pattern for Easy Import
# ============================================================================

# Global client instance - created once, reused across the application
_db_client: Optional[MongoDBClient] = None


def get_db_client() -> MongoDBClient:
    """
    Get or create the singleton MongoDB client instance.
    
    This ensures only one client connection is used throughout the
    application, following the singleton pattern.
    
    Returns:
        The shared MongoDBClient instance.
    """
    global _db_client
    if _db_client is None:
        _db_client = MongoDBClient()
    return _db_client


# ============================================================================
# CLI Entry Point
# ============================================================================

def main():
    """
    CLI entry point for viewing pipeline runs.
    
    Provides a simple command-line interface to query the MongoDB
    database and display pipeline run history.
    
    Usage:
        python db_client.py              # List last 10 runs
        python db_client.py --limit 5    # List last 5 runs
        python db_client.py --id <id>    # Show specific run details
    """
    import sys
    import json
    
    # ---- Load Environment Variables ----
    from pathlib import Path
    env_file = Path(".env")
    if env_file.exists():
        with open(env_file) as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))
    
    # ---- Connect to MongoDB ----
    db = get_db_client()
    if not db.connect():
        print("Failed to connect to MongoDB")
        sys.exit(1)
    
    # ---- Parse Command Line Arguments ----
    limit = 10
    run_id = None
    for i, arg in enumerate(sys.argv[1:]):
        if arg == "--limit" and i + 2 <= len(sys.argv):
            limit = int(sys.argv[i + 2])
        elif arg == "--id" and i + 2 <= len(sys.argv):
            run_id = sys.argv[i + 2]
    
    # ---- Execute Query ----
    if run_id:
        # Get specific run by ID
        run = db.get_run_by_id(run_id)
        if run:
            print(json.dumps(run, indent=2, default=str))
        else:
            print(f"Run {run_id} not found")
    else:
        # List recent runs
        runs = db.get_pipeline_runs(limit=limit)
        if runs:
            print(f"Found {len(runs)} pipeline run(s):\n")
            for run in runs:
                print(f"ID: {run['_id']}")
                print(f"  Status: {run.get('status', 'N/A')}")
                print(f"  Created: {run.get('created_at', 'N/A')}")
                print(f"  Variants: {len(run.get('variants', []))} generated")
                print(f"  Movie: {run.get('movie', 'N/A')}")
                print()
        else:
            print("No pipeline runs found yet.")
    
    # ---- Cleanup ----
    db.close()


# Run main() when script is executed directly
if __name__ == "__main__":
    main()
