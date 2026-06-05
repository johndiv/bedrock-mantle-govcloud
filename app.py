#!/usr/bin/env python3
from aws_cdk import App
from stacks.bedrock_api_key_stack import BedrockApiKeyStack

app = App()

BedrockApiKeyStack(
    app,
    "BedrockMantleApiKeyStack",
    env={"region": "us-gov-west-1"},
    description="Bedrock API key for Mantle OpenAI-compatible endpoint in GovCloud",
)

app.synth()
