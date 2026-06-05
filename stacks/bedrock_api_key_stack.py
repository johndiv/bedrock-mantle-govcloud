from aws_cdk import (
    Stack,
    CfnOutput,
    RemovalPolicy,
    Duration,
    CustomResource,
    custom_resources as cr,
)
from aws_cdk import aws_iam as iam
from aws_cdk import aws_lambda as _lambda
from aws_cdk import aws_secretsmanager as secretsmanager
from constructs import Construct


KEY_GENERATOR_CODE = """
import os
import json
import boto3
import cfnresponse

def handler(event, context):
    iam_client = boto3.client('iam')
    sm_client = boto3.client('secretsmanager')

    user_name = os.environ['IAM_USER_NAME']
    secret_arn = os.environ['SECRET_ARN']

    try:
        request_type = event['RequestType']

        if request_type in ('Create', 'Update'):
            if request_type == 'Update':
                existing = iam_client.list_service_specific_credentials(
                    UserName=user_name,
                    ServiceName='bedrock.amazonaws.com'
                )
                for cred in existing.get('ServiceSpecificCredentials', []):
                    iam_client.delete_service_specific_credential(
                        UserName=user_name,
                        ServiceSpecificCredentialId=cred['ServiceSpecificCredentialId']
                    )

            response = iam_client.create_service_specific_credential(
                UserName=user_name,
                ServiceName='bedrock.amazonaws.com'
            )

            api_key = response['ServiceSpecificCredential']['ServiceCredentialSecret']
            credential_id = response['ServiceSpecificCredential']['ServiceSpecificCredentialId']

            sm_client.put_secret_value(
                SecretId=secret_arn,
                SecretString=json.dumps({
                    'api_key': api_key,
                    'credential_id': credential_id,
                    'user_name': user_name,
                    'endpoint': 'https://bedrock-mantle.us-gov-west-1.api.aws/openai/v1'
                })
            )

            cfnresponse.send(event, context, cfnresponse.SUCCESS, {
                'CredentialId': credential_id
            })

        elif request_type == 'Delete':
            existing = iam_client.list_service_specific_credentials(
                UserName=user_name,
                ServiceName='bedrock.amazonaws.com'
            )
            for cred in existing.get('ServiceSpecificCredentials', []):
                iam_client.delete_service_specific_credential(
                    UserName=user_name,
                    ServiceSpecificCredentialId=cred['ServiceSpecificCredentialId']
                )

            cfnresponse.send(event, context, cfnresponse.SUCCESS, {})

    except Exception as e:
        print(f"Error: {str(e)}")
        cfnresponse.send(event, context, cfnresponse.FAILED, {'Error': str(e)})
"""


class BedrockApiKeyStack(Stack):
    """Creates an IAM user with Bedrock permissions and generates a
    service-specific credential (Bedrock API key) for use with the
    Mantle OpenAI-compatible endpoint in GovCloud."""

    def __init__(self, scope: Construct, construct_id: str, **kwargs) -> None:
        super().__init__(scope, construct_id, **kwargs)

        # IAM User for Bedrock API Key
        bedrock_user = iam.User(
            self, "BedrockApiUser",
            user_name="bedrock-mantle-api-user",
        )

        bedrock_user.add_managed_policy(
            iam.ManagedPolicy.from_aws_managed_policy_name("AmazonBedrockLimitedAccess")
        )

        bedrock_user.add_to_policy(
            iam.PolicyStatement(
                sid="AllowBedrockInvoke",
                effect=iam.Effect.ALLOW,
                actions=[
                    "bedrock:InvokeModel",
                    "bedrock:InvokeModelWithResponseStream",
                    "bedrock:Converse",
                    "bedrock:ConverseStream",
                    "bedrock:CallWithBearerToken",
                ],
                resources=["*"],
            )
        )

        bedrock_user.add_to_policy(
            iam.PolicyStatement(
                sid="AllowBedrockMantle",
                effect=iam.Effect.ALLOW,
                actions=["bedrock-mantle:*"],
                resources=["*"],
            )
        )

        # Secret to store the API key
        api_key_secret = secretsmanager.Secret(
            self, "BedrockApiKeySecret",
            secret_name="bedrock-mantle-api-key",
            description="Bedrock API key for Mantle OpenAI-compatible endpoint (GovCloud)",
            removal_policy=RemovalPolicy.DESTROY,
        )

        # Custom Resource Lambda to create the service-specific credential
        key_generator_fn = _lambda.Function(
            self, "ApiKeyGeneratorFn",
            runtime=_lambda.Runtime.PYTHON_3_12,
            handler="index.handler",
            timeout=Duration.seconds(60),
            code=_lambda.Code.from_inline(KEY_GENERATOR_CODE),
            environment={
                "SECRET_ARN": api_key_secret.secret_arn,
                "IAM_USER_NAME": bedrock_user.user_name,
            },
        )

        key_generator_fn.add_to_role_policy(
            iam.PolicyStatement(
                actions=[
                    "iam:CreateServiceSpecificCredential",
                    "iam:DeleteServiceSpecificCredential",
                    "iam:ListServiceSpecificCredentials",
                    "iam:ResetServiceSpecificCredential",
                ],
                resources=[bedrock_user.user_arn],
            )
        )

        api_key_secret.grant_write(key_generator_fn)
        api_key_secret.grant_read(key_generator_fn)

        # Custom Resource trigger
        provider = cr.Provider(
            self, "ApiKeyProvider",
            on_event_handler=key_generator_fn,
        )

        CustomResource(
            self, "ApiKeyCustomResource",
            service_token=provider.service_token,
            properties={"RotationTrigger": "v1"},
        )

        # Outputs
        CfnOutput(self, "MantleEndpoint",
            value="https://bedrock-mantle.us-gov-west-1.api.aws/openai/v1",
            description="Bedrock Mantle OpenAI-compatible endpoint (GovCloud West)",
        )

        CfnOutput(self, "ApiKeySecretArn",
            value=api_key_secret.secret_arn,
            description="Secrets Manager ARN containing the Bedrock API key",
        )

        CfnOutput(self, "IamUserArn",
            value=bedrock_user.user_arn,
            description="IAM user ARN associated with the Bedrock API key",
        )

        CfnOutput(self, "UsageExample",
            value=(
                "curl https://bedrock-mantle.us-gov-west-1.api.aws/openai/v1/chat/completions "
                '-H "Authorization: Bearer $(aws secretsmanager get-secret-value '
                '--secret-id bedrock-mantle-api-key --query SecretString --output text | '
                'python3 -c \'import sys,json;print(json.load(sys.stdin)[\"api_key\"])\')" '
                '-H "Content-Type: application/json" '
                '-d \'{"model":"us.anthropic.claude-sonnet-4-6","messages":[{"role":"user","content":"Hello"}]}\''
            ),
            description="Example curl command using the API key from Secrets Manager",
        )
