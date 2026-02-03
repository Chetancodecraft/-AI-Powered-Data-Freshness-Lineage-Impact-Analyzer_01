from enum import Enum

class EventType(str, Enum):
    RUN_START = "RUN_START"
    RUN_END = "RUN_END"
    FRESHNESS_UPDATE = "FRESHNESS_UPDATE"

class EventStatus(str, Enum):
    SUCCESS = "SUCCESS"
    FAILED = "FAILED"
    DELAYED = "DELAYED"

class AssetType(str, Enum):
    PIPELINE = "PIPELINE"
    DATASET = "DATASET"
    TABLE = "TABLE"
    DASHBOARD = "DASHBOARD"
