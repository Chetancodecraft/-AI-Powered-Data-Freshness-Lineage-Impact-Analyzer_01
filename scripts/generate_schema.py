import json
from app.schemas.event import EventIngest

schema = EventIngest.model_json_schema()

print(json.dumps(schema, indent=2))
