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

The Mantle endpoint (`https://bedrock-mantle.us-gov-west-1.api.aws`) exposes an OpenAI-compatible API backed by Amazon Bedrock. It supports two authentication methods:

### Authentication Methods

**1. API Key (Bearer Token)** — Uses the service-specific credential stored in Secrets Manager. This works like a standard OpenAI API key, making it easy to integrate with existing OpenAI-compatible clients and SDKs.

**2. SigV4 (AWS Profile Credentials)** — Signs requests using your AWS IAM credentials via Signature Version 4. No API key retrieval needed; authentication is handled directly by your configured AWS profile. This is the standard AWS authentication mechanism.

### Test Client

The included `test_client.sh` demonstrates both authentication approaches:

```bash
# List models via API key (Bearer token)
./test_client.sh models

# List models via SigV4 (AWS profile credentials)
./test_client.sh models-sigv4

# Send a chat completion request via API key
./test_client.sh chat "Hello, world"

# Use a different model
BEDROCK_MODEL=us.meta.llama3-2-90b-instruct-v1:0 ./test_client.sh chat "Hi"
```

By default the client uses the `govcloud` AWS profile. Override with `AWS_PROFILE`:

```bash
AWS_PROFILE=govcloud ./test_client.sh models
```

### Direct Usage Examples

**API Key approach** — retrieve the key from Secrets Manager and pass it as a Bearer token:

```bash
API_KEY=$(aws secretsmanager get-secret-value \
  --secret-id bedrock-mantle-api-key \
  --query SecretString --output text \
  --profile govcloud | python3 -c 'import sys,json;print(json.load(sys.stdin)["api_key"])')

curl https://bedrock-mantle.us-gov-west-1.api.aws/openai/v1/models \
  -H "Authorization: Bearer $API_KEY"
```

**SigV4 approach** — sign the request with AWS credentials (no API key needed):

```python
import boto3, requests, json
from botocore.auth import SigV4Auth
from botocore.awsrequest import AWSRequest

region = 'us-gov-west-1'
url = f"https://bedrock-mantle.{region}.api.aws/openai/v1/models"
session = boto3.Session(profile_name='govcloud', region_name=region)
credentials = session.get_credentials().get_frozen_credentials()
request = AWSRequest(method='GET', url=url, headers={'Content-Type': 'application/json'})
SigV4Auth(credentials, 'bedrock', region).add_auth(request)
resp = requests.get(request.url, headers=dict(request.headers))
print(json.dumps(resp.json(), indent=2))
```

## Destroy

```bash
cdk destroy --profile govcloud
```
