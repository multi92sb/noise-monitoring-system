import unittest
import json
import sys
import time
from decimal import Decimal
from unittest.mock import MagicMock, patch

# Mock boto3 before importing lambda handlers
class MockClientError(Exception):
    def __init__(self, response=None):
        self.response = response or {"Error": {"Code": "MockError", "Message": "mock"}}
        super().__init__(self.response["Error"]["Message"])

mock_boto3 = MagicMock()
sys.modules['boto3'] = mock_boto3
sys.modules['boto3.dynamodb.conditions'] = MagicMock()
sys.modules['botocore.exceptions'] = MagicMock(ClientError=MockClientError)

# Import the Lambda handlers
from backend.lambdas.telemetry_handler import lambda_handler as telemetry_handler
from backend.lambdas.alert_handler import lambda_handler as alert_handler
from backend.lambdas.api_handler import lambda_handler as api_handler


def api_auth(device_id=None):
    claims = {"custom:org_id": "default_org"}
    if device_id:
        claims["custom:device_id"] = device_id
    return {"authorizer": {"claims": claims}}

class TestBackendLambdas(unittest.TestCase):

    @patch('backend.lambdas.api_handler.table')
    def test_api_requires_authentication_and_ownership(self, mock_table):
        event = {
            "path": "/devices/sn-123/alerts",
            "httpMethod": "GET",
            "pathParameters": {"proxy": "devices/sn-123/alerts"},
        }
        self.assertEqual(api_handler(event, None)["statusCode"], 401)
        mock_table.get_item.assert_not_called()

        event["requestContext"] = api_auth()
        mock_table.get_item.return_value = {}
        self.assertEqual(api_handler(event, None)["statusCode"], 404)
        mock_table.get_item.assert_called_once_with(
            Key={"PK": "ORG#default_org", "SK": "DEVICE#sn-123"},
            ConsistentRead=True, ProjectionExpression="PK"
        )
        mock_table.query.assert_not_called()

    @patch('backend.lambdas.api_handler.table')
    def test_commands_reject_dashboard_and_other_device_identities(self, mock_table):
        for identity in (None, "sn-other"):
            with self.subTest(identity=identity):
                event = {
                    "path": "/devices/sn-123/commands",
                    "httpMethod": "GET",
                    "requestContext": api_auth(identity),
                }
                self.assertEqual(api_handler(event, None)["statusCode"], 403)
        mock_table.assert_not_called()
        mock_table.query.assert_not_called()

    def test_telemetry_handler_missing_fields(self):
        # Trigger event missing required device_id
        event = {"timestamp": 1782848920, "avg_db": 60.5}
        response = telemetry_handler(event, None)
        self.assertEqual(response["statusCode"], 400)
        self.assertIn("Missing required fields", response["body"])

    @patch('backend.lambdas.telemetry_handler.table')
    def test_telemetry_concurrent_initialization_keeps_both_readings(self, mock_table):
        conflict = MockClientError({
            "Error": {"Code": "ConditionalCheckFailedException", "Message": "condition failed"}
        })
        mock_table.update_item.side_effect = [conflict, {}]
        mock_table.put_item.side_effect = conflict
        event = {"device_id": "sn-123", "timestamp": 1782848920, "avg_db": 60.51, "peak_db": 75.22}

        self.assertEqual(telemetry_handler(event, None)["statusCode"], 200)
        first, retry = mock_table.update_item.call_args_list
        self.assertEqual(first, retry)
        self.assertEqual(retry.kwargs["ExpressionAttributeValues"], {
            ":avg": Decimal("60.5"), ":peak": Decimal("75.2")
        })
        item = mock_table.put_item.call_args.kwargs["Item"]
        self.assertIn(Decimal("60.5"), item["avg_db_array"])
        self.assertEqual(mock_table.put_item.call_args.kwargs["ConditionExpression"], "attribute_not_exists(PK)")

    def test_alert_handler_missing_fields(self):
        # Trigger event missing timestamp
        event = {"device_id": "sn-12345", "current_db": 85.0}
        response = alert_handler(event, None)
        self.assertEqual(response["statusCode"], 400)

    @patch('backend.lambdas.api_handler.table')
    def test_api_handler_get_devices(self, mock_table):
        # Mock DynamoDB response for querying devices
        mock_table.query.return_value = {
            "Items": [
                {"PK": "ORG#default_org", "SK": "DEVICE#sn-123", "name": "Test Node"}
            ]
        }
        
        event = {
            "path": "/devices",
            "httpMethod": "GET",
            "requestContext": {
                "authorizer": {
                    "claims": {"custom:org_id": "default_org"}
                }
            }
        }
        
        response = api_handler(event, None)
        self.assertEqual(response["statusCode"], 200)
        body = json.loads(response["body"])
        self.assertEqual(len(body), 1)
        self.assertEqual(body[0]["name"], "Test Node")
        self.assertTrue(body[0]["alert_enabled"])
        self.assertEqual(body[0]["alert_duration_minutes"], 10)
        self.assertEqual(body[0]["quiet_hours_start"], "22:00")

    @patch('backend.lambdas.api_handler.table')
    def test_api_handler_update_device_accepts_alert_tuning(self, mock_table):
        event = {
            "path": "/devices/sn-123",
            "httpMethod": "PUT",
            "pathParameters": {"id": "sn-123"},
            "body": json.dumps({
                "name": "Balcony Node",
                "alert_enabled": True,
                "db_threshold": 76,
                "alert_duration_minutes": 8,
                "quiet_hours_enabled": True,
                "quiet_hours_start": "22:00",
                "quiet_hours_end": "07:00",
                "quiet_hours_db_threshold": 65,
                "alert_phone": "+336123456"
            }),
            "requestContext": {
                "authorizer": {
                    "claims": {"custom:org_id": "default_org"}
                }
            }
        }

        response = api_handler(event, None)

        self.assertEqual(response["statusCode"], 200)
        update_args = mock_table.update_item.call_args.kwargs
        values = update_args["ExpressionAttributeValues"]
        self.assertEqual(values[":duration"], 8)
        self.assertEqual(values[":db_threshold"], Decimal("76.0"))
        self.assertEqual(values[":quiet_threshold"], Decimal("65.0"))
        self.assertTrue(values[":quiet_enabled"])

    @patch('backend.lambdas.api_handler.table')
    def test_api_handler_update_device_rejects_invalid_duration(self, mock_table):
        event = {
            "path": "/devices/sn-123",
            "httpMethod": "PUT",
            "pathParameters": {"id": "sn-123"},
            "body": json.dumps({
                "name": "Balcony Node",
                "db_threshold": 76,
                "alert_duration_minutes": 0,
                "quiet_hours_start": "22:00",
                "quiet_hours_end": "07:00",
                "quiet_hours_db_threshold": 65
            }),
            "requestContext": api_auth()
        }

        response = api_handler(event, None)

        self.assertEqual(response["statusCode"], 400)
        mock_table.update_item.assert_not_called()

    @patch('backend.lambdas.api_handler.table')
    def test_api_handler_update_device_rejects_invalid_threshold(self, mock_table):
        event = {
            "path": "/devices/sn-123",
            "httpMethod": "PUT",
            "pathParameters": {"id": "sn-123"},
            "body": json.dumps({
                "name": "Balcony Node",
                "db_threshold": 10,
                "alert_duration_minutes": 10,
                "quiet_hours_start": "22:00",
                "quiet_hours_end": "07:00",
                "quiet_hours_db_threshold": 65
            }),
            "requestContext": api_auth()
        }

        response = api_handler(event, None)

        self.assertEqual(response["statusCode"], 400)
        mock_table.update_item.assert_not_called()

    @patch('backend.lambdas.api_handler.table')
    def test_api_handler_update_device_rejects_invalid_quiet_hour_format(self, mock_table):
        event = {
            "path": "/devices/sn-123",
            "httpMethod": "PUT",
            "pathParameters": {"id": "sn-123"},
            "body": json.dumps({
                "name": "Balcony Node",
                "db_threshold": 76,
                "alert_duration_minutes": 10,
                "quiet_hours_start": "25:00",
                "quiet_hours_end": "07:00",
                "quiet_hours_db_threshold": 65
            }),
            "requestContext": api_auth()
        }

        response = api_handler(event, None)

        self.assertEqual(response["statusCode"], 400)
        mock_table.update_item.assert_not_called()

    @patch('backend.lambdas.alert_handler.sns')
    @patch('backend.lambdas.alert_handler.table')
    def test_alert_handler_creates_bookmarks_for_paired_cameras(self, mock_table, mock_sns):
        """A Noise Event on a camera-paired Device creates one Event Bookmark per paired camera."""
        mock_table.query.side_effect = [
            {"Items": [{"name": "Balcony Node", "alert_phone": ""}]},  # device config
            {
                "Items": [
                    {"camera_id": "cam-1", "name": "Delivery Area", "x_addr": "http://192.168.1.42/onvif/device_service", "status": "paired"},
                    {"camera_id": "cam-2", "name": "Entrance", "x_addr": "http://192.168.1.43/onvif/device_service", "status": "paired"},
                    {"camera_id": "cam-3", "name": "Pending", "x_addr": "http://192.168.1.44/onvif/device_service", "status": "pending"},
                ]
            },  # cameras
        ]
        event = {
            "device_id": "sn-123",
            "timestamp": 1782849520,
            "current_db": 88.5,
            "duration_minutes": 8,
            "threshold_config": 76.0,
            "effective_threshold": 65.0,
            "quiet_hours_active": True,
            "sound_class": "crate_banging"
        }

        response = alert_handler(event, None)
        self.assertEqual(response["statusCode"], 200)

        # Two bookmarks should be created (only paired cameras)
        bookmark_calls = [c.kwargs["Item"] for c in mock_table.put_item.call_args_list if c.kwargs["Item"].get("SK", "").startswith("BOOKMARK#")]
        self.assertEqual(len(bookmark_calls), 2)

        camera_ids = {c["camera_id"] for c in bookmark_calls}
        self.assertEqual(camera_ids, {"cam-1", "cam-2"})

        # Verify the bookmark structure for the first camera
        cam1 = next(c for c in bookmark_calls if c["camera_id"] == "cam-1")
        self.assertEqual(cam1["PK"], "DEVICE#sn-123")
        self.assertTrue(cam1["SK"].startswith("BOOKMARK#1782849520#cam-1"))
        self.assertEqual(cam1["event_timestamp"], "1782849520")
        self.assertEqual(cam1["event_start"], 1782849520)
        self.assertEqual(cam1["event_end"], 1782849520 + 8 * 60)
        self.assertIn("Delivery Area", cam1["where_to_view"])
        self.assertIn("http://192.168.1.42/onvif/device_service", cam1["where_to_view"])

    @patch('backend.lambdas.alert_handler.sns')
    @patch('backend.lambdas.alert_handler.table')
    def test_alert_handler_creates_no_bookmarks_for_audio_only_device(self, mock_table, mock_sns):
        """A Noise Event on an Audio-Only Device (no paired cameras) creates no bookmarks."""
        mock_table.query.side_effect = [
            {"Items": [{"name": "Balcony Node", "alert_phone": ""}]},  # device config
            {"Items": []},  # no cameras
        ]
        event = {
            "device_id": "sn-123",
            "timestamp": 1782849520,
            "current_db": 88.5,
            "duration_minutes": 8,
            "threshold_config": 76.0,
            "effective_threshold": 65.0,
            "quiet_hours_active": True,
            "sound_class": "crate_banging"
        }

        alert_handler(event, None)

        bookmark_calls = [c.kwargs["Item"] for c in mock_table.put_item.call_args_list if c.kwargs["Item"].get("SK", "").startswith("BOOKMARK#")]
        self.assertEqual(len(bookmark_calls), 0)

    @patch('backend.lambdas.alert_handler.sns')
    @patch('backend.lambdas.alert_handler.table')
    def test_alert_handler_logs_effective_threshold_metadata(self, mock_table, mock_sns):
        mock_table.query.return_value = {
            "Items": [
                {"name": "Balcony Node", "alert_phone": "+336123456"}
            ]
        }
        event = {
            "device_id": "sn-123",
            "timestamp": 1782849520,
            "current_db": 88.5,
            "duration_minutes": 8,
            "threshold_config": 76.0,
            "effective_threshold": 65.0,
            "quiet_hours_active": True
        }

        response = alert_handler(event, None)

        self.assertEqual(response["statusCode"], 200)
        item = mock_table.put_item.call_args.kwargs["Item"]
        self.assertEqual(item["alert_duration_minutes"], 8)
        self.assertEqual(item["effective_threshold"], Decimal("65.0"))
        self.assertTrue(item["quiet_hours_active"])
        mock_sns.publish.assert_called_once()

    @patch('backend.lambdas.alert_handler.sns')
    @patch('backend.lambdas.alert_handler.table')
    def test_alert_handler_defaults_sound_class_to_unknown(self, mock_table, mock_sns):
        """When the device payload omits sound_class, the stored Noise Event defaults to 'unknown'."""
        mock_table.query.return_value = {
            "Items": [
                {"name": "Balcony Node", "alert_phone": "+336123456"}
            ]
        }
        event = {
            "device_id": "sn-123",
            "timestamp": 1782849520,
            "current_db": 88.5,
            "duration_minutes": 8,
            "threshold_config": 76.0,
            "effective_threshold": 65.0,
            "quiet_hours_active": True
        }

        response = alert_handler(event, None)

        self.assertEqual(response["statusCode"], 200)
        item = mock_table.put_item.call_args.kwargs["Item"]
        self.assertEqual(item["sound_class"], "unknown")

    @patch('backend.lambdas.alert_handler.sns')
    @patch('backend.lambdas.alert_handler.table')
    def test_alert_handler_preserves_sound_class_from_payload(self, mock_table, mock_sns):
        """When the device payload includes a sound_class, it is stored on the Noise Event."""
        mock_table.query.return_value = {
            "Items": [
                {"name": "Balcony Node", "alert_phone": "+336123456"}
            ]
        }
        event = {
            "device_id": "sn-123",
            "timestamp": 1782849520,
            "current_db": 88.5,
            "duration_minutes": 8,
            "threshold_config": 76.0,
            "effective_threshold": 65.0,
            "quiet_hours_active": True,
            "sound_class": "crate_banging"
        }

        response = alert_handler(event, None)

        self.assertEqual(response["statusCode"], 200)
        item = mock_table.put_item.call_args.kwargs["Item"]
        self.assertEqual(item["sound_class"], "crate_banging")

    @patch('backend.lambdas.alert_handler.sns')
    @patch('backend.lambdas.alert_handler.table')
    def test_alert_handler_sms_includes_sound_class(self, mock_table, mock_sns):
        """The SMS alert message includes the Sound Class label (US-10)."""
        mock_table.query.return_value = {
            "Items": [
                {"name": "Balcony Node", "alert_phone": "+336123456"}
            ]
        }
        event = {
            "device_id": "sn-123",
            "timestamp": 1782849520,
            "current_db": 88.5,
            "duration_minutes": 8,
            "threshold_config": 76.0,
            "effective_threshold": 65.0,
            "quiet_hours_active": True,
            "sound_class": "crate_banging"
        }

        alert_handler(event, None)

        sms_message = mock_sns.publish.call_args.kwargs["Message"]
        self.assertIn("crate_banging", sms_message)

    @patch('backend.lambdas.api_handler.table')
    def test_api_handler_get_alerts_returns_sound_class(self, mock_table):
        """get_device_alerts returns items with sound_class, defaulting to 'unknown' for legacy records."""
        mock_table.query.return_value = {
            "Items": [
                {
                    "PK": "DEVICE#sn-123",
                    "SK": "EVENT#1782849520",
                    "peak_db": Decimal("88.5"),
                    "duration_minutes": 8,
                    "threshold_config": Decimal("76.0"),
                    "sound_class": "talking"
                },
                {
                    "PK": "DEVICE#sn-123",
                    "SK": "EVENT#1782848000",
                    "peak_db": Decimal("82.0"),
                    "duration_minutes": 10,
                    "threshold_config": Decimal("80.0")
                }
            ]
        }

        event = {
            "path": "/devices/sn-123/alerts",
            "httpMethod": "GET",
            "pathParameters": {"id": "sn-123"},
            "requestContext": {
                "authorizer": {
                    "claims": {"custom:org_id": "default_org"}
                }
            }
        }

        response = api_handler(event, None)
        self.assertEqual(response["statusCode"], 200)
        alerts = json.loads(response["body"])
        self.assertEqual(len(alerts), 2)
        self.assertEqual(alerts[0]["sound_class"], "talking")
        self.assertEqual(alerts[1]["sound_class"], "unknown")

    @patch('backend.lambdas.api_handler.table')
    def test_api_handler_get_alerts_includes_event_bookmarks(self, mock_table):
        """get_device_alerts embeds Event Bookmarks for each Noise Event."""
        mock_table.query.side_effect = [
            {
                "Items": [
                    {
                        "PK": "DEVICE#sn-123",
                        "SK": "EVENT#1782849520",
                        "peak_db": Decimal("88.5"),
                        "duration_minutes": 8,
                        "threshold_config": Decimal("76.0"),
                        "sound_class": "crate_banging",
                        "timestamp": 1782849520
                    }
                ]
            },  # events
            {
                "Items": [
                    {
                        "PK": "DEVICE#sn-123",
                        "SK": "BOOKMARK#1782849520#cam-1",
                        "event_timestamp": "1782849520",
                        "camera_id": "cam-1",
                        "camera_name": "Delivery Area",
                        "x_addr": "http://192.168.1.42/onvif/device_service",
                        "event_start": 1782849520,
                        "event_end": 1782849520 + 8 * 60,
                        "where_to_view": "View footage on Delivery Area between 2026-07-29 12:38:40 UTC and 2026-07-29 12:46:40 UTC."
                    }
                ]
            },  # bookmarks
        ]

        event = {
            "path": "/devices/sn-123/alerts",
            "httpMethod": "GET",
            "pathParameters": {"id": "sn-123"},
            "requestContext": {
                "authorizer": {
                    "claims": {"custom:org_id": "default_org"}
                }
            }
        }

        response = api_handler(event, None)
        self.assertEqual(response["statusCode"], 200)
        alerts = json.loads(response["body"])
        self.assertEqual(len(alerts), 1)
        self.assertEqual(len(alerts[0]["bookmarks"]), 1)
        self.assertEqual(alerts[0]["bookmarks"][0]["camera_id"], "cam-1")
        self.assertEqual(alerts[0]["bookmarks"][0]["camera_name"], "Delivery Area")
        self.assertIn("Delivery Area", alerts[0]["bookmarks"][0]["where_to_view"])

    @patch('backend.lambdas.api_handler.table')
    def test_api_handler_get_alerts_defaults_empty_bookmarks(self, mock_table):
        """Events without bookmarks receive an empty bookmarks array."""
        mock_table.query.side_effect = [
            {
                "Items": [
                    {
                        "PK": "DEVICE#sn-123",
                        "SK": "EVENT#1782849520",
                        "peak_db": Decimal("88.5"),
                        "duration_minutes": 8,
                        "threshold_config": Decimal("76.0"),
                        "sound_class": "crate_banging",
                        "timestamp": 1782849520
                    }
                ]
            },  # events
            {"Items": []},  # no bookmarks
        ]

        event = {
            "path": "/devices/sn-123/alerts",
            "httpMethod": "GET",
            "pathParameters": {"id": "sn-123"},
            "requestContext": {
                "authorizer": {
                    "claims": {"custom:org_id": "default_org"}
                }
            }
        }

        response = api_handler(event, None)
        self.assertEqual(response["statusCode"], 200)
        alerts = json.loads(response["body"])
        self.assertEqual(alerts[0]["bookmarks"], [])

    @patch('backend.lambdas.api_handler.table')
    def test_api_handler_get_cameras_returns_paired_cameras(self, mock_table):
        """GET /devices/{id}/cameras returns Paired Camera metadata only (no credentials)."""
        mock_table.query.return_value = {
            "Items": [
                {
                    "PK": "DEVICE#sn-123",
                    "SK": "CAMERA#cam-1",
                    "camera_id": "cam-1",
                    "name": "Delivery Area",
                    "vendor": "Hikvision",
                    "model": "DS-2CD2347G2-LU",
                    "x_addr": "http://192.168.1.42/onvif/device_service",
                    "status": "paired"
                }
            ]
        }

        event = {
            "path": "/devices/sn-123/cameras",
            "httpMethod": "GET",
            "pathParameters": {"id": "sn-123"},
            "requestContext": {
                "authorizer": {
                    "claims": {"custom:org_id": "default_org"}
                }
            }
        }

        response = api_handler(event, None)
        self.assertEqual(response["statusCode"], 200)
        cameras = json.loads(response["body"])
        self.assertEqual(len(cameras), 1)
        self.assertEqual(cameras[0]["camera_id"], "cam-1")
        self.assertEqual(cameras[0]["status"], "paired")
        self.assertNotIn("username", cameras[0])
        self.assertNotIn("password", cameras[0])

    @patch('backend.lambdas.api_handler.table')
    def test_api_handler_request_discovery_creates_command(self, mock_table):
        """POST /devices/{id}/cameras/discover queues a device-side discovery command."""
        event = {
            "path": "/devices/sn-123/cameras/discover",
            "httpMethod": "POST",
            "pathParameters": {"id": "sn-123"},
            "requestContext": {
                "authorizer": {
                    "claims": {"custom:org_id": "default_org"}
                }
            }
        }

        response = api_handler(event, None)
        self.assertEqual(response["statusCode"], 202)

        put_item = mock_table.put_item.call_args.kwargs["Item"]
        self.assertEqual(put_item["PK"], "DEVICE#sn-123")
        self.assertTrue(put_item["SK"].startswith("COMMAND#"))
        self.assertEqual(put_item["command"], "discover_cameras")
        self.assertIn("payload", put_item)

    @patch('backend.lambdas.api_handler.table')
    def test_api_handler_create_camera_stores_metadata_not_credentials(self, mock_table):
        """Pairing stores camera metadata in DynamoDB and credentials only in a device command."""
        event = {
            "path": "/devices/sn-123/cameras",
            "httpMethod": "POST",
            "pathParameters": {"id": "sn-123"},
            "body": json.dumps({
                "camera_id": "cam-1",
                "name": "Delivery Area",
                "vendor": "Hikvision",
                "model": "DS-2CD2347G2-LU",
                "x_addr": "http://192.168.1.42/onvif/device_service",
                "username": "admin",
                "password": "secret123"
            }),
            "requestContext": {
                "authorizer": {
                    "claims": {"custom:org_id": "default_org"}
                }
            }
        }

        response = api_handler(event, None)
        self.assertEqual(response["statusCode"], 201)

        calls = [call.kwargs["Item"] for call in mock_table.put_item.call_args_list]
        camera_items = [c for c in calls if c.get("SK", "").startswith("CAMERA#")]
        command_items = [c for c in calls if c.get("SK", "").startswith("COMMAND#")]

        self.assertEqual(len(camera_items), 1)
        camera = camera_items[0]
        self.assertEqual(camera["camera_id"], "cam-1")
        self.assertEqual(camera["status"], "pending")
        self.assertNotIn("username", camera)
        self.assertNotIn("password", camera)

        self.assertEqual(len(command_items), 1)
        command = command_items[0]
        payload = json.loads(command["payload"])
        self.assertEqual(payload["camera_id"], "cam-1")
        self.assertEqual(payload["username"], "admin")
        self.assertEqual(payload["password"], "secret123")

    @patch('backend.lambdas.api_handler.table')
    def test_api_handler_delete_camera_removes_metadata(self, mock_table):
        """DELETE /devices/{id}/cameras/{cameraId} removes the camera registry item."""
        event = {
            "path": "/devices/sn-123/cameras/cam-1",
            "httpMethod": "DELETE",
            "pathParameters": {"id": "sn-123", "cameraId": "cam-1"},
            "requestContext": {
                "authorizer": {
                    "claims": {"custom:org_id": "default_org"}
                }
            }
        }

        response = api_handler(event, None)
        self.assertEqual(response["statusCode"], 200)

        delete_key = mock_table.delete_item.call_args.kwargs["Key"]
        self.assertEqual(delete_key["PK"], "DEVICE#sn-123")
        self.assertEqual(delete_key["SK"], "CAMERA#cam-1")

    @patch('backend.lambdas.api_handler.table')
    def test_api_handler_device_reports_discovery_result(self, mock_table):
        """The Device posts discovered cameras; backend stores them as discovered metadata."""
        event = {
            "path": "/devices/sn-123/cameras/discovery-result",
            "httpMethod": "POST",
            "pathParameters": {"id": "sn-123"},
            "body": json.dumps({
                "cameras": [
                    {
                        "camera_id": "cam-onvif-1",
                        "name": "ONVIF Camera 1",
                        "vendor": "Hikvision",
                        "model": "DS-2CD2347G2-LU",
                        "x_addr": "http://192.168.1.42/onvif/device_service"
                    }
                ]
            }),
            "requestContext": api_auth("sn-123")
        }

        response = api_handler(event, None)
        self.assertEqual(response["statusCode"], 200)

        put_item = mock_table.put_item.call_args.kwargs["Item"]
        self.assertEqual(put_item["PK"], "DEVICE#sn-123")
        self.assertEqual(put_item["SK"], "CAMERA#cam-onvif-1")
        self.assertEqual(put_item["status"], "discovered")

    @patch('backend.lambdas.api_handler.table')
    def test_api_handler_device_reports_test_connect_result(self, mock_table):
        """The Device reports test-connect outcome; backend updates camera status."""
        event = {
            "path": "/devices/sn-123/cameras/cam-1/test-connect",
            "httpMethod": "POST",
            "pathParameters": {"proxy": "devices/sn-123/cameras/cam-1/test-connect"},
            "body": json.dumps({"success": True, "reason": ""}),
            "requestContext": api_auth("sn-123")
        }

        response = api_handler(event, None)
        self.assertEqual(response["statusCode"], 200)

        update_args = mock_table.update_item.call_args.kwargs
        self.assertEqual(update_args["Key"]["PK"], "DEVICE#sn-123")
        self.assertEqual(update_args["Key"]["SK"], "CAMERA#cam-1")
        values = update_args["ExpressionAttributeValues"]
        self.assertEqual(values[":status"], "paired")

    @patch('backend.lambdas.api_handler.table')
    def test_api_handler_get_device_commands(self, mock_table):
        """GET /devices/{id}/commands lets the Device poll pending commands."""
        mock_table.query.return_value = {
            "Items": [
                {
                    "PK": "DEVICE#sn-123",
                    "SK": "COMMAND#1782849520000",
                    "command": "pair_camera",
                    "payload": json.dumps({"camera_id": "cam-1", "username": "admin"}),
                    "expires_at": int(time.time()) + 60,
                },
                {"command": "expired", "expires_at": 1},
                {"command": "legacy-without-expiry"},
            ]
        }

        event = {
            "path": "/devices/sn-123/commands",
            "httpMethod": "GET",
            "pathParameters": {"proxy": "devices/sn-123/commands"},
            "requestContext": api_auth("sn-123")
        }

        response = api_handler(event, None)
        self.assertEqual(response["statusCode"], 200)
        commands = json.loads(response["body"])
        self.assertEqual(len(commands), 1)
        self.assertEqual(commands[0]["command"], "pair_camera")

    @patch('backend.lambdas.api_handler.table')
    def test_api_handler_get_speakers_returns_metadata(self, mock_table):
        """GET /devices/{id}/speakers returns Paired Speaker metadata only (no credentials)."""
        mock_table.query.return_value = {
            "Items": [
                {
                    "PK": "DEVICE#sn-123",
                    "SK": "SPEAKER#spk-1",
                    "speaker_id": "spk-1",
                    "name": "Delivery Area Speaker",
                    "vendor": "Hikvision",
                    "model": "DS-PA2A",
                    "host": "192.168.1.50",
                    "status": "paired"
                }
            ]
        }

        event = {
            "path": "/devices/sn-123/speakers",
            "httpMethod": "GET",
            "pathParameters": {"id": "sn-123"},
            "requestContext": {
                "authorizer": {
                    "claims": {"custom:org_id": "default_org"}
                }
            }
        }

        response = api_handler(event, None)
        self.assertEqual(response["statusCode"], 200)
        speakers = json.loads(response["body"])
        self.assertEqual(len(speakers), 1)
        self.assertEqual(speakers[0]["speaker_id"], "spk-1")
        self.assertEqual(speakers[0]["status"], "paired")
        self.assertNotIn("username", speakers[0])
        self.assertNotIn("password", speakers[0])

    @patch('backend.lambdas.api_handler.table')
    def test_api_handler_create_speaker_stores_metadata_not_credentials(self, mock_table):
        """Pairing a speaker stores metadata in DynamoDB and credentials only in a device command."""
        event = {
            "path": "/devices/sn-123/speakers",
            "httpMethod": "POST",
            "pathParameters": {"id": "sn-123"},
            "body": json.dumps({
                "speaker_id": "spk-1",
                "name": "Delivery Area Speaker",
                "vendor": "Hikvision",
                "model": "DS-PA2A",
                "host": "192.168.1.50",
                "username": "admin",
                "password": "secret123"
            }),
            "requestContext": {
                "authorizer": {
                    "claims": {"custom:org_id": "default_org"}
                }
            }
        }

        response = api_handler(event, None)
        self.assertEqual(response["statusCode"], 201)

        calls = [call.kwargs["Item"] for call in mock_table.put_item.call_args_list]
        speaker_items = [c for c in calls if c.get("SK", "").startswith("SPEAKER#")]
        command_items = [c for c in calls if c.get("SK", "").startswith("COMMAND#")]

        self.assertEqual(len(speaker_items), 1)
        speaker = speaker_items[0]
        self.assertEqual(speaker["speaker_id"], "spk-1")
        self.assertEqual(speaker["status"], "pending")
        self.assertNotIn("username", speaker)
        self.assertNotIn("password", speaker)

        self.assertEqual(len(command_items), 1)
        command = command_items[0]
        payload = json.loads(command["payload"])
        self.assertEqual(payload["speaker_id"], "spk-1")
        self.assertEqual(payload["username"], "admin")
        self.assertEqual(payload["password"], "secret123")

    @patch('backend.lambdas.api_handler.table')
    def test_api_handler_delete_speaker_removes_metadata(self, mock_table):
        """DELETE /devices/{id}/speakers/{speakerId} removes the speaker registry item."""
        event = {
            "path": "/devices/sn-123/speakers/spk-1",
            "httpMethod": "DELETE",
            "pathParameters": {"id": "sn-123", "speakerId": "spk-1"},
            "requestContext": {
                "authorizer": {
                    "claims": {"custom:org_id": "default_org"}
                }
            }
        }

        response = api_handler(event, None)
        self.assertEqual(response["statusCode"], 200)

        delete_key = mock_table.delete_item.call_args.kwargs["Key"]
        self.assertEqual(delete_key["PK"], "DEVICE#sn-123")
        self.assertEqual(delete_key["SK"], "SPEAKER#spk-1")

    @patch('backend.lambdas.api_handler.table')
    def test_api_handler_device_reports_speaker_test_connect_result(self, mock_table):
        """The Device reports speaker test-connect outcome; backend updates speaker status."""
        event = {
            "path": "/devices/sn-123/speakers/spk-1/test-connect",
            "httpMethod": "POST",
            "pathParameters": {"id": "sn-123", "speakerId": "spk-1"},
            "body": json.dumps({"success": True, "reason": ""}),
            "requestContext": api_auth("sn-123")
        }

        response = api_handler(event, None)
        self.assertEqual(response["statusCode"], 200)

        update_args = mock_table.update_item.call_args.kwargs
        self.assertEqual(update_args["Key"]["PK"], "DEVICE#sn-123")
        self.assertEqual(update_args["Key"]["SK"], "SPEAKER#spk-1")
        values = update_args["ExpressionAttributeValues"]
        self.assertEqual(values[":status"], "paired")

    @patch('backend.lambdas.alert_handler.sns')
    @patch('backend.lambdas.alert_handler.table')
    def test_alert_handler_initializes_empty_deterrent_actions(self, mock_table, mock_sns):
        """A Noise Event is created with an empty deterrent_actions array."""
        mock_table.query.return_value = {
            "Items": [{"name": "Balcony Node", "alert_phone": ""}]
        }
        event = {
            "device_id": "sn-123",
            "timestamp": 1782849520,
            "current_db": 88.5,
            "duration_minutes": 8,
            "threshold_config": 76.0,
            "effective_threshold": 65.0,
            "quiet_hours_active": True,
            "sound_class": "crate_banging"
        }

        response = alert_handler(event, None)
        self.assertEqual(response["statusCode"], 200)
        item = mock_table.put_item.call_args.kwargs["Item"]
        self.assertEqual(item["deterrent_actions"], [])

if __name__ == "__main__":
    unittest.main()
