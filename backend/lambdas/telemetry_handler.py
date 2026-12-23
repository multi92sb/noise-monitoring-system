import os
import boto3
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from botocore.exceptions import ClientError

# Initialize DynamoDB client
dynamodb = boto3.resource('dynamodb')
TABLE_NAME = os.environ.get('TABLE_NAME', 'noise_monitoring_mvp')
table = dynamodb.Table(TABLE_NAME)

def lambda_handler(event, context):
    """
    Receives periodic telemetry from IoT Core and writes it to DynamoDB
    using a compact daily array structure to save costs.
    """
    device_id = event.get('device_id')
    timestamp = event.get('timestamp')
    
    if not device_id or not timestamp:
        print("Error: Missing required fields (device_id, timestamp)")
        return {"statusCode": 400, "body": "Missing required fields"}

    try:
        dt = datetime.fromtimestamp(timestamp, tz=timezone.utc)
        avg_db = Decimal(str(event['avg_db'])).quantize(Decimal('0.1'))
        peak_db = Decimal(str(event['peak_db'])).quantize(Decimal('0.1'))
        if not avg_db.is_finite() or not peak_db.is_finite():
            raise ValueError("Non-finite reading")
    except (KeyError, InvalidOperation, TypeError, ValueError, OverflowError, OSError):
        return {"statusCode": 400, "body": "Invalid telemetry"}

    date_str = dt.strftime('%Y-%m-%d')
    minute_index = (dt.hour * 60) + dt.minute

    pk = f"DEVICE#{device_id}"
    sk = f"TELEMETRY#{date_str}"

    # A conditional create prevents concurrent first readings overwriting one another.
    try:
        update_minute(pk, sk, minute_index, avg_db, peak_db)
    except ClientError as e:
        if e.response['Error']['Code'] != 'ConditionalCheckFailedException':
            raise
        try:
            initialize_daily_arrays(pk, sk, minute_index, avg_db, peak_db)
        except ClientError as conflict:
            if conflict.response['Error']['Code'] != 'ConditionalCheckFailedException':
                raise
            update_minute(pk, sk, minute_index, avg_db, peak_db)

    return {"statusCode": 200, "body": "Telemetry logged successfully"}

def update_minute(pk, sk, index, avg_db, peak_db):
    table.update_item(
        Key={'PK': pk, 'SK': sk},
        ConditionExpression="attribute_exists(PK)",
        UpdateExpression=f"SET avg_db_array[{index}] = :avg, peak_db_array[{index}] = :peak",
        ExpressionAttributeValues={':avg': avg_db, ':peak': peak_db}
    )

def initialize_daily_arrays(pk, sk, index, avg_val, peak_val):
    avg_array = [0] * 1440
    peak_array = [0] * 1440
    avg_array[index] = avg_val
    peak_array[index] = peak_val
    table.put_item(
        Item={
            'PK': pk,
            'SK': sk,
            'avg_db_array': avg_array,
            'peak_db_array': peak_array,
            'last_updated': int(datetime.now(timezone.utc).timestamp())
        },
        ConditionExpression="attribute_not_exists(PK)"
    )
