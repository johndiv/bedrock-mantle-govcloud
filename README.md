# Bedrock Mantle API Key Provisioning (GovCloud)

CDK stack that provisions a Bedrock API key for the Mantle OpenAI-compatible endpoint in AWS GovCloud (us-gov-west-1).

## What it creates

- IAM user (`bedrock-mantle-api-user`) with AmazonBedrockLimitedAccess policy
- Service-specific credential (Bedrock API key) via Custom Resource Lambda
- Secrets Manager secret (`bedrock-mantle-api-key`) storing the API key
- Outputs the Mantle endpoint URL and usage example

## Prerequisites

- AWS GovCloud account with credentials configured
- Model access enabled in the Bedrock console for desired models
- CDK bootstrapped in your GovCloud account:
  ```
  cdk bootstrap aws://<ACCOUNT_ID>/us-gov-west-1 --profile govcloud
  ```
- Python 3.9+
- AWS CDK CLI (`npm install -g aws-cdk`)

## Deploy

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

cdk deploy --profile govcloud
```

## Usage

After deployment, retrieve the API key and call the endpoint:

```bash
API_KEY=$(aws secretsmanager get-secret-value \
  --secret-id bedrock-mantle-api-key \
  --query SecretString --output text \
  --profile blue | python3 -c 'import sys,json;print(json.load(sys.stdin)["api_key"])')

# OpenAI Responses API
curl https://bedrock-mantle.us-gov-west-1.api.aws/openai/v1/responses \
  -H "Authorization: Bearer $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"model":"openai.gpt-5.4","input":"Hello"}'
```

## Destroy

```bash
cdk destroy --profile govcloud
```
