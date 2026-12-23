import os
import json
import boto3
import re
import time
from decimal import Decimal
from boto3.dynamodb.conditions import Key

# Initialize DynamoDB client
dynamodb = boto3.resource('dynamodb')
TABLE_NAME = os.environ.get('TABLE_NAME', 'noise_monitoring_mvp')
table = dynamodb.Table(TABLE_NAME)

DEFAULT_ALERT_CONFIG = {
    "alert_enabled": True,
    "db_threshold": 80,
    "alert_duration_minutes": 10,
    "quiet_hours_enabled": False,
    "quiet_hours_start": "22:00",
    "quiet_hours_end": "07:00",
    "quiet_hours_db_threshold": 70,
    "alert_phone": ""
}

TIME_RE = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")

# Helper class to convert DynamoDB Decimal to Python float/int for JSON serialization
class DecimalEncoder(json.JSONEncoder):
    def default(self, o):
        if isinstance(o, Decimal):
            return int(o) if o % 1 == 0 else float(o)
        return super(DecimalEncoder, self).default(o)

def lambda_handler(event, context):
    """
    Exposes REST routes for the React Web Dashboard to interact with.
    Authorizes tenants using Cognito JWT claims.
    """
    path = event.get('path', '')
    http_method = event.get('httpMethod', '')
    query_params = event.get('queryStringParameters', {}) or {}
    path_parameters = {}
    # API Gateway's greedy proxy provides only the path parameter named 'proxy'.
    segments = path.strip('/').split('/')
    if len(segments) >= 2 and segments[0] == 'devices':
        path_parameters['id'] = segments[1]
        if len(segments) >= 4 and segments[2] in ('cameras', 'speakers'):
            parameter = 'cameraId' if segments[2] == 'cameras' else 'speakerId'
            path_parameters[parameter] = segments[3]

    request_context = event.get('requestContext', {}) or {}
    authorizer = request_context.get('authorizer', {}) or {}
    claims = authorizer.get('claims', {}) or {}
    if http_method == 'OPTIONS':
        return build_response(200, {})
    if not claims:
        return build_response(401, {"error": "Authentication required"})

    org_id = claims.get('custom:org_id')
    if not org_id:
        return build_response(403, {"error": "Organization membership required"})

    device_id = path_parameters.get('id')
    resource = tuple(segments[2:])
    route = (http_method, resource)
    is_device_route = bool(device_id) and (
        route in {('GET', ('commands',)), ('POST', ('cameras', 'discovery-result'))}
        or (http_method == 'POST' and len(resource) == 3
            and resource[0] in ('cameras', 'speakers') and resource[2] == 'test-connect')
    )
    device_identity = claims.get('custom:device_id')
    if is_device_route and (not device_identity or device_identity != device_id):
        return build_response(403, {"error": "Device authentication required"})
    if device_identity and not is_device_route:
        return build_response(403, {"error": "Dashboard authentication required"})

    try:
        if device_id and not table.get_item(
            Key={'PK': f'ORG#{org_id}', 'SK': f'DEVICE#{device_id}'},
            ConsistentRead=True,
            ProjectionExpression='PK'
        ).get('Item'):
            return build_response(404, {"error": "Device not found"})

        # Route 1: GET /devices
        if path == "/devices" and http_method == "GET":
            return get_devices(org_id)
            
        # Route 2: PUT /devices/{id}
        if not device_id:
            return build_response(404, {"error": "Endpoint not found"})
        if route == ('PUT', ()):
            device_id = path_parameters.get('id')
            body = json.loads(event.get('body', '{}'))
            return update_device(org_id, device_id, body)
            
        # Route 3: GET /devices/{id}/history
        elif route == ('GET', ('history',)):
            device_id = path_parameters.get('id')
            date_str = query_params.get('date', datetime_now_str())
            return get_device_history(device_id, date_str)
            
        # Route 4: GET /devices/{id}/alerts
        elif route == ('GET', ('alerts',)):
            device_id = path_parameters.get('id')
            return get_device_alerts(device_id)

        # Route 5: Camera pairing routes
        elif route == ('POST', ('cameras', 'discover',)):
            device_id = path_parameters.get('id')
            return request_camera_discovery(device_id)

        elif route == ('POST', ('cameras', 'discovery-result',)):
            device_id = path_parameters.get('id')
            body = json.loads(event.get('body', '{}'))
            return receive_discovery_result(device_id, body)

        elif route == ('GET', ('cameras',)):
            device_id = path_parameters.get('id')
            return get_cameras(device_id)

        elif route == ('POST', ('cameras',)):
            device_id = path_parameters.get('id')
            body = json.loads(event.get('body', '{}'))
            return create_camera(device_id, body)

        elif re.match(r"^/devices/[^/]+/cameras/[^/]+/test-connect$", path) and http_method == "POST":
            device_id = path_parameters.get('id')
            camera_id = path_parameters.get('cameraId')
            body = json.loads(event.get('body', '{}'))
            return report_test_connect(device_id, camera_id, body)

        elif re.match(r"^/devices/[^/]+/cameras/[^/]+$", path) and http_method == "DELETE":
            device_id = path_parameters.get('id')
            camera_id = path_parameters.get('cameraId')
            return delete_camera(device_id, camera_id)

        # Route 6: Speaker pairing routes
        elif route == ('GET', ('speakers',)):
            device_id = path_parameters.get('id')
            return get_speakers(device_id)

        elif route == ('POST', ('speakers',)):
            device_id = path_parameters.get('id')
            body = json.loads(event.get('body', '{}'))
            return create_speaker(device_id, body)

        elif re.match(r"^/devices/[^/]+/speakers/[^/]+/test-connect$", path) and http_method == "POST":
            device_id = path_parameters.get('id')
            speaker_id = path_parameters.get('speakerId')
            body = json.loads(event.get('body', '{}'))
            return report_speaker_test_connect(device_id, speaker_id, body)

        elif re.match(r"^/devices/[^/]+/speakers/[^/]+$", path) and http_method == "DELETE":
            device_id = path_parameters.get('id')
            speaker_id = path_parameters.get('speakerId')
            return delete_speaker(device_id, speaker_id)

        # Route 7: Device config command polling
        elif re.match(r"^/devices/[^/]+/commands$", path) and http_method == "GET":
            device_id = path_parameters.get('id')
            return get_device_commands(device_id)

        # Catch-All
        return build_response(404, {"error": f"Endpoint not found: {http_method} {path}"})

    except (json.JSONDecodeError, TypeError):
        return build_response(400, {"error": "Invalid request body"})
    except Exception as e:
        print(f"API request failed: {type(e).__name__}")
        return build_response(500, {"error": "Internal server error"})

# ----------------------------------------------------
# Route Handlers
# ----------------------------------------------------

def get_devices(org_id):
    """
    Retrieves all registered noise monitors for the given tenant organization.
    """
    response = table.query(
        KeyConditionExpression=Key('PK').eq(f"ORG#{org_id}") & Key('SK').begins_with("DEVICE#")
    )
    devices = [normalize_device(item) for item in response.get('Items', [])]
    return build_response(200, devices)

def update_device(org_id, device_id, body):
    """
    Updates the device configuration (friendly name, alert thresholds, alert contacts).
    """
    if not device_id:
        return build_response(400, {"error": "Missing device ID"})

    config_or_error = validate_device_config(body)
    if "error" in config_or_error:
        return build_response(400, {"error": config_or_error["error"]})

    name = body.get('name', 'Living Room Sensor')
    config = config_or_error

    pk = f"ORG#{org_id}"
    sk = f"DEVICE#{device_id}"

    # Use update_item to only set the properties updated by the tenant dashboard
    table.update_item(
        Key={'PK': pk, 'SK': sk},
        UpdateExpression=(
            "SET #n = :name, alert_enabled = :alert_enabled, "
            "db_threshold = :db_threshold, alert_duration_minutes = :duration, "
            "quiet_hours_enabled = :quiet_enabled, quiet_hours_start = :quiet_start, "
            "quiet_hours_end = :quiet_end, quiet_hours_db_threshold = :quiet_threshold, "
            "alert_phone = :phone"
        ),
        ExpressionAttributeNames={'#n': 'name'},
        ExpressionAttributeValues={
            ':name': name,
            ':alert_enabled': config['alert_enabled'],
            ':db_threshold': Decimal(str(config['db_threshold'])),
            ':duration': config['alert_duration_minutes'],
            ':quiet_enabled': config['quiet_hours_enabled'],
            ':quiet_start': config['quiet_hours_start'],
            ':quiet_end': config['quiet_hours_end'],
            ':quiet_threshold': Decimal(str(config['quiet_hours_db_threshold'])),
            ':phone': config['alert_phone']
        }
    )
    
    return build_response(200, {"status": "success", "device_id": device_id})

def get_device_history(device_id, date_str):
    """
    Retrieves a single compact array containing 1,440 dBA minutes log.
    """
    if not device_id:
        return build_response(400, {"error": "Missing device ID"})

    pk = f"DEVICE#{device_id}"
    sk = f"TELEMETRY#{date_str}"

    response = table.get_item(Key={'PK': pk, 'SK': sk})
    item = response.get('Item')
    
    if not item:
        # If no telemetry exists yet, return empty arrays to avoid graphing errors
        return build_response(200, {
            "device_id": device_id,
            "date": date_str,
            "avg_db_array": [0.0] * 1440,
            "peak_db_array": [0.0] * 1440
        })

    return build_response(200, {
        "device_id": device_id,
        "date": date_str,
        "avg_db_array": item.get('avg_db_array', [0.0] * 1440),
        "peak_db_array": item.get('peak_db_array', [0.0] * 1440)
    })

def get_device_alerts(device_id):
    """
    Retrieves historical alert logs associated with a single device,
    with Event Bookmarks embedded for Complaint Evidence.
    """
    if not device_id:
        return build_response(400, {"error": "Missing device ID"})

    pk = f"DEVICE#{device_id}"

    response = table.query(
        KeyConditionExpression=Key('PK').eq(pk) & Key('SK').begins_with("EVENT#")
    )
    alerts = [normalize_alert(item) for item in response.get('Items', [])]

    # Fetch bookmarks in a single query and attach them to their events.
    bookmarks_response = table.query(
        KeyConditionExpression=Key('PK').eq(pk) & Key('SK').begins_with("BOOKMARK#")
    )
    bookmarks_by_event = {}
    for bookmark in bookmarks_response.get('Items', []):
        event_ts = bookmark.get('event_timestamp')
        bookmarks_by_event.setdefault(event_ts, []).append(normalize_bookmark(bookmark))

    for alert in alerts:
        alert['bookmarks'] = bookmarks_by_event.get(str(alert.get('timestamp', '')), [])

    return build_response(200, alerts)

def normalize_device(item):
    """
    Adds alert-tuning defaults to older device records without requiring a table migration.
    """
    normalized = dict(item)
    for key, value in DEFAULT_ALERT_CONFIG.items():
        normalized.setdefault(key, value)

    if "id" not in normalized and isinstance(normalized.get("SK"), str):
        normalized["id"] = normalized["SK"].replace("DEVICE#", "", 1)

    return normalized

def normalize_alert(item):
    """
    Adds sound_class and deterrent_actions defaults to older event records without requiring a table migration.
    """
    normalized = dict(item)
    normalized.setdefault("sound_class", "unknown")
    normalized.setdefault("bookmarks", [])
    normalized.setdefault("deterrent_actions", [])
    return normalized

def normalize_bookmark(item):
    """
    Returns a bookmark suitable for dashboard evidence views.
    No video, no audio, no credentials — only where/when to look.
    """
    return {
        "camera_id": item.get("camera_id"),
        "camera_name": item.get("camera_name"),
        "x_addr": item.get("x_addr"),
        "event_start": item.get("event_start"),
        "event_end": item.get("event_end"),
        "where_to_view": item.get("where_to_view")
    }

# ----------------------------------------------------
# Paired Camera Registry
# ----------------------------------------------------

def get_cameras(device_id):
    """Returns Paired Camera metadata for a device (credentials are never returned)."""
    if not device_id:
        return build_response(400, {"error": "Missing device ID"})

    pk = f"DEVICE#{device_id}"
    response = table.query(
        KeyConditionExpression=Key('PK').eq(pk) & Key('SK').begins_with("CAMERA#")
    )
    cameras = [normalize_camera(item) for item in response.get('Items', [])]
    return build_response(200, cameras)

def request_camera_discovery(device_id):
    """Dashboard asks the Device to discover ONVIF cameras on its LAN."""
    if not device_id:
        return build_response(400, {"error": "Missing device ID"})

    _put_command(device_id, "discover_cameras", {})
    return build_response(202, {"status": "discovery_requested", "device_id": device_id})

def receive_discovery_result(device_id, body):
    """The Device reports cameras it found on the LAN."""
    if not device_id:
        return build_response(400, {"error": "Missing device ID"})

    cameras = body.get('cameras', [])
    if not isinstance(cameras, list):
        return build_response(400, {"error": "cameras must be an array"})

    pk = f"DEVICE#{device_id}"
    for camera in cameras:
        camera_id = camera.get('camera_id')
        if not camera_id:
            continue
        table.put_item(
            Item={
                'PK': pk,
                'SK': f"CAMERA#{camera_id}",
                'camera_id': camera_id,
                'name': camera.get('name', 'Unknown Camera'),
                'vendor': camera.get('vendor', 'unknown'),
                'model': camera.get('model', ''),
                'x_addr': camera.get('x_addr', ''),
                'status': 'discovered'
            }
        )

    return build_response(200, {"discovered": len(cameras)})

def create_camera(device_id, body):
    """Pair a camera: store metadata, queue credentials to the Device via config channel."""
    if not device_id:
        return build_response(400, {"error": "Missing device ID"})

    required = ['camera_id', 'name', 'vendor', 'x_addr']
    missing = [field for field in required if field not in body]
    if missing:
        return build_response(400, {"error": f"Missing required fields: {', '.join(missing)}"})

    camera_id = body['camera_id']
    pk = f"DEVICE#{device_id}"

    # The pairing record contains metadata only.
    table.put_item(
        Item={
            'PK': pk,
            'SK': f"CAMERA#{camera_id}",
            'camera_id': camera_id,
            'name': body['name'],
            'vendor': body['vendor'],
            'model': body.get('model', ''),
            'x_addr': body['x_addr'],
            'status': 'pending'
        }
    )

    # The authenticated device consumes credentials from the short-lived command.
    _put_command(device_id, "pair_camera", {
        "camera_id": camera_id,
        "x_addr": body['x_addr'],
        "username": body.get('username', ''),
        "password": body.get('password', '')
    })

    camera = {
        "camera_id": camera_id,
        "name": body['name'],
        "vendor": body['vendor'],
        "model": body.get('model', ''),
        "x_addr": body['x_addr'],
        "status": "pending"
    }
    return build_response(201, camera)

def delete_camera(device_id, camera_id):
    """Unpair a camera: remove cloud metadata and Device-side credentials."""
    if not device_id or not camera_id:
        return build_response(400, {"error": "Missing device ID or camera ID"})

    pk = f"DEVICE#{device_id}"
    table.delete_item(Key={'PK': pk, 'SK': f"CAMERA#{camera_id}"})
    _put_command(device_id, "unpair_camera", {"camera_id": camera_id})
    return build_response(200, {"status": "deleted", "camera_id": camera_id})

def report_test_connect(device_id, camera_id, body):
    """The Device reports the outcome of a camera test-connect."""
    if not device_id or not camera_id:
        return build_response(400, {"error": "Missing device ID or camera ID"})

    pk = f"DEVICE#{device_id}"
    sk = f"CAMERA#{camera_id}"
    success = bool(body.get('success', False))
    status = "paired" if success else "failed"

    table.update_item(
        Key={'PK': pk, 'SK': sk},
        UpdateExpression="SET #status = :status, test_connect_reason = :reason",
        ExpressionAttributeNames={'#status': 'status'},
        ExpressionAttributeValues={
            ':status': status,
            ':reason': str(body.get('reason', ''))
        }
    )
    return build_response(200, {"camera_id": camera_id, "status": status})

def get_device_commands(device_id):
    """The Device polls pending config commands (e.g., pair_camera, discover_cameras)."""
    if not device_id:
        return build_response(400, {"error": "Missing device ID"})

    pk = f"DEVICE#{device_id}"
    response = table.query(
        KeyConditionExpression=Key('PK').eq(pk) & Key('SK').begins_with("COMMAND#")
    )
    now = int(time.time())
    commands = [
        {
            "command": item.get("command"),
            "payload": item.get("payload", "{}"),
            "timestamp": item.get("SK", "").replace("COMMAND#", "")
        }
        for item in response.get('Items', []) if item.get('expires_at', 0) > now
    ]
    return build_response(200, commands)

def normalize_camera(item):
    """Strip internal fields before returning Paired Camera metadata."""
    normalized = {
        "camera_id": item.get("camera_id"),
        "name": item.get("name"),
        "vendor": item.get("vendor"),
        "model": item.get("model"),
        "x_addr": item.get("x_addr"),
        "status": item.get("status", "unknown")
    }
    return normalized

# ----------------------------------------------------
# Paired Speaker Registry
# ----------------------------------------------------

def get_speakers(device_id):
    """Returns Paired Speaker metadata for a device (credentials are never returned)."""
    if not device_id:
        return build_response(400, {"error": "Missing device ID"})

    pk = f"DEVICE#{device_id}"
    response = table.query(
        KeyConditionExpression=Key('PK').eq(pk) & Key('SK').begins_with("SPEAKER#")
    )
    speakers = [normalize_speaker(item) for item in response.get('Items', [])]
    return build_response(200, speakers)

def create_speaker(device_id, body):
    """Pair a speaker: store metadata, queue credentials to the Device via config channel."""
    if not device_id:
        return build_response(400, {"error": "Missing device ID"})

    required = ['speaker_id', 'name', 'host']
    missing = [field for field in required if field not in body]
    if missing:
        return build_response(400, {"error": f"Missing required fields: {', '.join(missing)}"})

    speaker_id = body['speaker_id']
    pk = f"DEVICE#{device_id}"

    # The pairing record contains metadata only.
    table.put_item(
        Item={
            'PK': pk,
            'SK': f"SPEAKER#{speaker_id}",
            'speaker_id': speaker_id,
            'name': body['name'],
            'vendor': body.get('vendor', 'Hikvision'),
            'model': body.get('model', ''),
            'host': body['host'],
            'status': 'pending'
        }
    )

    # The authenticated device consumes credentials from the short-lived command.
    _put_command(device_id, "pair_speaker", {
        "speaker_id": speaker_id,
        "host": body['host'],
        "username": body.get('username', ''),
        "password": body.get('password', '')
    })

    speaker = {
        "speaker_id": speaker_id,
        "name": body['name'],
        "vendor": body.get('vendor', 'Hikvision'),
        "model": body.get('model', ''),
        "host": body['host'],
        "status": "pending"
    }
    return build_response(201, speaker)

def delete_speaker(device_id, speaker_id):
    """Unpair a speaker: remove cloud metadata and Device-side credentials."""
    if not device_id or not speaker_id:
        return build_response(400, {"error": "Missing device ID or speaker ID"})

    pk = f"DEVICE#{device_id}"
    table.delete_item(Key={'PK': pk, 'SK': f"SPEAKER#{speaker_id}"})
    _put_command(device_id, "unpair_speaker", {"speaker_id": speaker_id})
    return build_response(200, {"status": "deleted", "speaker_id": speaker_id})

def report_speaker_test_connect(device_id, speaker_id, body):
    """The Device reports the outcome of a speaker test-connect."""
    if not device_id or not speaker_id:
        return build_response(400, {"error": "Missing device ID or speaker ID"})

    pk = f"DEVICE#{device_id}"
    sk = f"SPEAKER#{speaker_id}"
    success = bool(body.get('success', False))
    status = "paired" if success else "failed"

    table.update_item(
        Key={'PK': pk, 'SK': sk},
        UpdateExpression="SET #status = :status, test_connect_reason = :reason",
        ExpressionAttributeNames={'#status': 'status'},
        ExpressionAttributeValues={
            ':status': status,
            ':reason': str(body.get('reason', ''))
        }
    )
    return build_response(200, {"speaker_id": speaker_id, "status": status})

def normalize_speaker(item):
    """Strip internal fields before returning Paired Speaker metadata."""
    normalized = {
        "speaker_id": item.get("speaker_id"),
        "name": item.get("name"),
        "vendor": item.get("vendor"),
        "model": item.get("model"),
        "host": item.get("host"),
        "status": item.get("status", "unknown")
    }
    return normalized

def _put_command(device_id, command, payload):
    """Write a device-config command item for the Device to poll."""
    pk = f"DEVICE#{device_id}"
    now = time.time()
    sk = f"COMMAND#{int(now * 1000)}"
    table.put_item(
        Item={
            'PK': pk,
            'SK': sk,
            'command': command,
            'payload': json.dumps(payload),
            'expires_at': int(now) + 900
        }
    )

# ----------------------------------------------------
# Device Config Validation
# ----------------------------------------------------

def validate_device_config(body):
    """
    Validates and coerces dashboard-owned alert settings.
    """
    try:
        alert_enabled = coerce_bool(body.get('alert_enabled', DEFAULT_ALERT_CONFIG['alert_enabled']))
        db_threshold = coerce_threshold(body.get('db_threshold', DEFAULT_ALERT_CONFIG['db_threshold']), 'db_threshold')
        alert_duration_minutes = int(body.get('alert_duration_minutes', DEFAULT_ALERT_CONFIG['alert_duration_minutes']))
        quiet_hours_enabled = coerce_bool(body.get('quiet_hours_enabled', DEFAULT_ALERT_CONFIG['quiet_hours_enabled']))
        quiet_hours_start = str(body.get('quiet_hours_start', DEFAULT_ALERT_CONFIG['quiet_hours_start']))
        quiet_hours_end = str(body.get('quiet_hours_end', DEFAULT_ALERT_CONFIG['quiet_hours_end']))
        quiet_hours_db_threshold = coerce_threshold(
            body.get('quiet_hours_db_threshold', DEFAULT_ALERT_CONFIG['quiet_hours_db_threshold']),
            'quiet_hours_db_threshold'
        )
    except (TypeError, ValueError) as exc:
        return {"error": str(exc)}

    if alert_duration_minutes < 1 or alert_duration_minutes > 60:
        return {"error": "alert_duration_minutes must be between 1 and 60"}

    if not TIME_RE.match(quiet_hours_start):
        return {"error": "quiet_hours_start must use HH:mm format"}

    if not TIME_RE.match(quiet_hours_end):
        return {"error": "quiet_hours_end must use HH:mm format"}

    return {
        "alert_enabled": alert_enabled,
        "db_threshold": db_threshold,
        "alert_duration_minutes": alert_duration_minutes,
        "quiet_hours_enabled": quiet_hours_enabled,
        "quiet_hours_start": quiet_hours_start,
        "quiet_hours_end": quiet_hours_end,
        "quiet_hours_db_threshold": quiet_hours_db_threshold,
        "alert_phone": str(body.get('alert_phone', DEFAULT_ALERT_CONFIG['alert_phone']))
    }

def coerce_bool(value):
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        lowered = value.lower()
        if lowered in ("true", "1", "yes"):
            return True
        if lowered in ("false", "0", "no"):
            return False
    raise ValueError("boolean alert settings must be true or false")

def coerce_threshold(value, field_name):
    threshold = float(value)
    if not 30 <= threshold <= 120:
        raise ValueError(f"{field_name} must be between 30 and 120")
    return threshold

# ----------------------------------------------------
# Utilities
# ----------------------------------------------------

def build_response(status_code, body):
    return {
        "statusCode": status_code,
        "headers": {
            "Content-Type": "application/json",
            "Cache-Control": "no-store",
            "Access-Control-Allow-Origin": "*", # CORS enabled for local/web dashboard calls
            "Access-Control-Allow-Headers": "Content-Type,Authorization",
            "Access-Control-Allow-Methods": "GET,PUT,POST,DELETE,OPTIONS"
        },
        "body": json.dumps(body, cls=DecimalEncoder)
    }

def datetime_now_str():
    from datetime import datetime
    return datetime.utcnow().strftime('%Y-%m-%d')
