variable "aws_region" {
  description = "AWS region to deploy resources into"
  type        = string
  default     = "eu-west-1"
}

variable "project_name" {
  description = "Project name tag"
  type        = string
  default     = "noise-monitoring-mvp"
}

variable "environment" {
  description = "Target execution environment"
  type        = string
  default     = "production"
}

variable "dynamodb_table_name" {
  description = "The name of the single DynamoDB table"
  type        = string
  default     = "noise_monitoring_mvp"
}

variable "cognito_user_pool_arn" {
  description = "ARN of the Cognito user pool that authenticates API clients"
  type        = string

  validation {
    condition     = can(regex("^arn:[a-z0-9-]+:cognito-idp:[a-z0-9-]+:[0-9]{12}:userpool/[a-zA-Z0-9_-]+$", var.cognito_user_pool_arn))
    error_message = "Provide a valid Cognito user pool ARN."
  }
}

variable "cognito_app_client_id" {
  description = "Cognito app client ID expected in the API ID token audience"
  type        = string

  validation {
    condition     = can(regex("^[a-zA-Z0-9]+$", var.cognito_app_client_id))
    error_message = "Provide a valid Cognito app client ID."
  }
}
