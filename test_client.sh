#!/usr/bin/env bash
set -euo pipefail

REGION="us-gov-west-1"
ENDPOINT="https://bedrock-mantle.${REGION}.api.aws/openai/v1"
PROFILE="${AWS_PROFILE:-govcloud}"
MODEL="${BEDROCK_MODEL:-us.anthropic.claude-3-5-sonnet-20241022-v2:0}"

get_api_key() {
  aws secretsmanager get-secret-value \
    --secret-id bedrock-mantle-api-key \
    --query SecretString --output text \
    --region "$REGION" \
    --profile "$PROFILE" | python3 -c 'import sys,json;print(json.load(sys.stdin)["api_key"])'
}

# List models using API key (Bearer token)
models_apikey() {
  local api_key
  api_key=$(get_api_key)
  echo "Listing models via Bearer token..."
  curl -s "${ENDPOINT}/models" \
    -H "Authorization: Bearer ${api_key}" | python3 -m json.tool
}

# List models using SigV4 (AWS profile credentials)
models_sigv4() {
  echo "Listing models via SigV4..."
  python3 -c "
import boto3, requests, json
from botocore.auth import SigV4Auth
from botocore.awsrequest import AWSRequest

region = '${REGION}'
url = 'https://bedrock-mantle.${REGION}.api.aws/openai/v1/models'
session = boto3.Session(profile_name='${PROFILE}', region_name=region)
credentials = session.get_credentials().get_frozen_credentials()
request = AWSRequest(method='GET', url=url, headers={'Content-Type': 'application/json'})
SigV4Auth(credentials, 'bedrock', region).add_auth(request)
resp = requests.get(request.url, headers=dict(request.headers))
print(json.dumps(resp.json(), indent=2))
"
}

# Send a chat completion request using API key
chat() {
  local api_key input="${1:-Hello}"
  api_key=$(get_api_key)
  echo "Sending chat request to ${MODEL}..."
  curl -s "${ENDPOINT}/chat/completions" \
    -H "Authorization: Bearer ${api_key}" \
    -H "Content-Type: application/json" \
    -d "{
      \"model\": \"${MODEL}\",
      \"messages\": [{\"role\": \"user\", \"content\": \"${input}\"}]
    }" | python3 -m json.tool
}

case "${1:-help}" in
  models)        models_apikey ;;
  models-sigv4)  models_sigv4 ;;
  chat)          chat "${2:-Hello}" ;;
  *)
    echo "Usage: $0 {models|models-sigv4|chat [message]}"
    echo ""
    echo "Environment variables:"
    echo "  AWS_PROFILE     AWS profile to use (default: govcloud)"
    echo "  BEDROCK_MODEL   Model ID for chat (default: us.anthropic.claude-3-5-sonnet-20241022-v2:0)"
    ;;
esac
