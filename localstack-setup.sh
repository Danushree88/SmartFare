#!/bin/bash
# LocalStack setup script - configures AWS services locally for the ride booking system
# Runs inside amazon/aws-cli container after LocalStack is healthy

set -e

LOCALSTACK_ENDPOINT="http://localstack:4566"
AWS_DEFAULT_REGION="us-east-1"
AWS_ACCESS_KEY_ID="test"
AWS_SECRET_ACCESS_KEY="test"

export AWS_DEFAULT_REGION AWS_ACCESS_KEY_ID AWS_SECRET_ACCESS_KEY

# Wrapper so every aws call targets LocalStack
awsl() {
  aws --endpoint-url="$LOCALSTACK_ENDPOINT" "$@"
}

echo "=== LocalStack Ride Booking System Setup ==="
echo "Endpoint: $LOCALSTACK_ENDPOINT"
echo ""

# Extra wait to ensure LocalStack services are fully ready
sleep 5

# --- SQS Queues ---
echo "Creating SQS queues..."

awsl sqs create-queue \
  --queue-name ride-booking-events \
  --attributes VisibilityTimeout=30,MessageRetentionPeriod=86400 \
  --query 'QueueUrl' --output text

awsl sqs create-queue \
  --queue-name driver-notification-events \
  --attributes VisibilityTimeout=30,MessageRetentionPeriod=86400 \
  --query 'QueueUrl' --output text

awsl sqs create-queue \
  --queue-name ride-events-dlq \
  --attributes MessageRetentionPeriod=604800 \
  --query 'QueueUrl' --output text

echo "SQS queues created."

# --- SNS Topics ---
echo "Creating SNS topics..."

RIDE_STATUS_ARN=$(awsl sns create-topic \
  --name ride-status-updates \
  --query 'TopicArn' --output text)

DRIVER_STATUS_ARN=$(awsl sns create-topic \
  --name driver-availability-updates \
  --query 'TopicArn' --output text)

echo "SNS topics created."
echo "  ride-status-updates:       $RIDE_STATUS_ARN"
echo "  driver-availability-updates: $DRIVER_STATUS_ARN"

# --- DynamoDB Tables ---
echo "Creating DynamoDB tables..."

awsl dynamodb create-table \
  --table-name ride-events \
  --attribute-definitions \
    AttributeName=rideId,AttributeType=S \
    AttributeName=createdAt,AttributeType=S \
  --key-schema \
    AttributeName=rideId,KeyType=HASH \
    AttributeName=createdAt,KeyType=RANGE \
  --billing-mode PAY_PER_REQUEST \
  --query 'TableDescription.TableName' --output text

awsl dynamodb create-table \
  --table-name driver-sessions \
  --attribute-definitions \
    AttributeName=driverId,AttributeType=S \
    AttributeName=sessionStart,AttributeType=S \
  --key-schema \
    AttributeName=driverId,KeyType=HASH \
    AttributeName=sessionStart,KeyType=RANGE \
  --billing-mode PAY_PER_REQUEST \
  --query 'TableDescription.TableName' --output text

awsl dynamodb create-table \
  --table-name pricing-logs \
  --attribute-definitions \
    AttributeName=logId,AttributeType=S \
  --key-schema \
    AttributeName=logId,KeyType=HASH \
  --billing-mode PAY_PER_REQUEST \
  --query 'TableDescription.TableName' --output text

echo "DynamoDB tables created."

# --- S3 Buckets ---
echo "Creating S3 buckets..."

awsl s3 mb s3://ride-booking-logs
awsl s3 mb s3://pricing-model-artifacts

echo "S3 buckets created."

# --- Subscribe SQS to SNS for ride status events ---
echo "Subscribing driver-notification-events queue to ride-status-updates topic..."

NOTIF_QUEUE_ARN=$(awsl sqs get-queue-attributes \
  --queue-url "$LOCALSTACK_ENDPOINT/000000000000/driver-notification-events" \
  --attribute-names QueueArn \
  --query 'Attributes.QueueArn' --output text)

awsl sns subscribe \
  --topic-arn "$RIDE_STATUS_ARN" \
  --protocol sqs \
  --notification-endpoint "$NOTIF_QUEUE_ARN" \
  --query 'SubscriptionArn' --output text

echo "SNS -> SQS subscription created."

# --- Print summary ---
echo ""
echo "=== Setup Complete ==="
echo "Resources:"
echo "  SQS: ride-booking-events, driver-notification-events, ride-events-dlq"
echo "  SNS: ride-status-updates, driver-availability-updates"
echo "  DynamoDB: ride-events, driver-sessions, pricing-logs"
echo "  S3: ride-booking-logs, pricing-model-artifacts"
