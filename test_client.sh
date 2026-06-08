#!/usr/bin/env bash
set -euo pipefail

REGION="us-gov-west-1"
ENDPOINT="https://bedrock-mantle.${REGION}.api.aws/openai/v1"
PROFILE="${AWS_PROFILE:-govcloud}"

get_api_key() {
  aws secretsmanager get-secret-value \
    --secret-id bedrock-mantle-api-key \
    --query SecretString --output text \
    --profile "$PROFILE" | python3 -c 'import sys,json;print(json.load(sys.stdin)["api_key"])'
}

# List models using API key (Bearer token)
models_apikey() {
  local api_key
  api_key=$(get_api_key)
  curl -s "$ENDPOINT/models" \
    -H "Authorization: Bearer $api_key" | python3 -m json.tool
}

# List models using SigV4 (AWS profile credentials)
models_sigv4() {
  python3 -c "
import boto3, requests, json
from botocore.auth import SigV4Auth
from botocore.awsrequest import AWSRequest
region = '$REGION'
url = f'https://bedrock-mantle.{region}.api.aws/v1/models'
session = boto3.Session(profile_name='$PROFILE')
request = AWSRequest(method='GET', url=url, headers={'Content-Type': 'application/json'})
SigV4Auth(session.get_credentials(), 'bedrock', region).add_auth(request)
resp = requests.get(request.url, headers=dict(request.headers))
print(json.dumps(resp.json(), indent=2))
"
}

chat() {
  local api_key input="${1:-Hello}"
  api_key=$(get_api_key)
  curl -s "$ENDPOINT/responses" \
    -H "Authorization: Bearer $api_key" \
    -H "Content-Type: application/json" \
    -d "{\"model\":\"openai.gpt-5.4\",\"input\":\"$input\"}" | python3 -m json.tool
}

case "${1:-help}" in
  models)        models_apikey ;;
  models-sigv4)  models_sigv4 ;;
  chat)          chat "${2:-Hello}" ;;
  *)             echo "Usage: $0 {models|models-sigv4|chat [message]}" ;;
esac
