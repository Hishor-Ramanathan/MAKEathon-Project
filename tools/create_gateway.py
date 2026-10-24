"""Create the AgentCore Gateway `pythia-gateway` with Cognito auth and one Lambda target per tool.

    python tools/deploy.py           # Lambdas first
    python tools/create_gateway.py

Safe to re-run: an existing gateway is reused and only missing targets are added.
Writes the gateway URL and the Cognito client credentials to `.env.gateway` (git-ignored).
Hand that file to Tim in person; it never goes into the repo or the sheet.
"""
import json
import logging
import os
import time

import boto3
from botocore.exceptions import ClientError
from bedrock_agentcore_starter_toolkit.operations.gateway.client import GatewayClient

from deploy import FUNCTIONS, REGION, REPO_ROOT

GATEWAY_NAME = "pythia-gateway"
SCHEMA_DIR = REPO_ROOT / "tools" / "schemas"
CREDENTIALS_FILE = REPO_ROOT / ".env.gateway"


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    control = boto3.client("bedrock-agentcore-control", region_name=REGION)
    gateway = find_gateway(control) or create_gateway()
    allow_gateway_to_invoke_tools(gateway["roleArn"])
    add_missing_targets(control, gateway["gatewayId"])
    write_credentials(gateway)
    print(f"\n{GATEWAY_NAME} ready: {gateway['gatewayUrl']}\ncredentials: {CREDENTIALS_FILE}")


def find_gateway(control) -> dict | None:
    for summary in control.list_gateways()["items"]:
        if summary["name"] == GATEWAY_NAME:
            return control.get_gateway(gatewayIdentifier=summary["gatewayId"])
    return None


def create_gateway() -> dict:
    """The starter toolkit sets up the Cognito pool, the gateway role (may invoke Lambda) and gateway logs."""
    toolkit = GatewayClient(region_name=REGION)
    cognito = toolkit.create_oauth_authorizer_with_cognito(GATEWAY_NAME)
    return toolkit.create_mcp_gateway(
        name=GATEWAY_NAME,
        authorizer_config=cognito["authorizer_config"],
        enable_semantic_search=False,  # 4 tools need no search tool in front of them
    )


def allow_gateway_to_invoke_tools(role_arn: str) -> None:
    """The toolkit's gateway role carries no Lambda permission; grant it ours, and only ours."""
    account = role_arn.split(":")[4]
    boto3.client("iam").put_role_policy(
        RoleName=role_arn.split("/")[-1],
        PolicyName="pythia-invoke-tools",
        PolicyDocument=json.dumps({"Version": "2012-10-17", "Statement": [{
            "Effect": "Allow",
            "Action": "lambda:InvokeFunction",
            "Resource": f"arn:aws:lambda:{REGION}:{account}:function:pythia-*",
        }]}),
    )


def add_missing_targets(control, gateway_id: str) -> None:
    existing = {t["name"] for t in control.list_gateway_targets(gatewayIdentifier=gateway_id)["items"]}
    lambda_client = boto3.client("lambda", region_name=REGION)
    for function_name, tool_name in FUNCTIONS.items():
        name = target_name_of(function_name)
        if name in existing:
            continue
        lambda_arn = lambda_client.get_function(FunctionName=function_name)["Configuration"]["FunctionArn"]
        tool_schema = json.loads((SCHEMA_DIR / f"{tool_name}.json").read_text(encoding="utf-8"))
        target_id = _create_target(control, gateway_id, name, lambda_arn, tool_schema)
        _wait_until_ready(control, gateway_id, target_id)
        print(f"target {name}: ready")


def target_name_of(function_name: str) -> str:
    """pythia-roi-calc -> roi-calc. Agents see the tool as `roi-calc___roi_calc`."""
    return function_name.removeprefix("pythia-")


def _create_target(control, gateway_id: str, name: str, lambda_arn: str, tool_schema: dict) -> str:
    # A freshly created gateway role needs a while before the gateway service may assume it.
    for attempt in range(20):
        try:
            return control.create_gateway_target(
                gatewayIdentifier=gateway_id,
                name=name,
                targetConfiguration={"mcp": {"lambda": {"lambdaArn": lambda_arn,
                                                        "toolSchema": {"inlinePayload": [tool_schema]}}}},
                credentialProviderConfigurations=[{"credentialProviderType": "GATEWAY_IAM_ROLE"}],
            )["targetId"]
        except ClientError as error:
            # Both messages mean a fresh role or policy has not propagated through IAM yet.
            is_role_not_ready = any(m in str(error) for m in ("not authorized to perform AssumeRole",
                                                              "lacks permission to invoke Lambda"))
            if not is_role_not_ready or attempt == 19:
                raise
            print(f"target {name}: gateway role not ready yet, retrying")
            time.sleep(10)


def _wait_until_ready(control, gateway_id: str, target_id: str) -> None:
    for _ in range(60):
        target = control.get_gateway_target(gatewayIdentifier=gateway_id, targetId=target_id)
        if target["status"] == "READY":
            return
        if target["status"] == "FAILED":
            raise RuntimeError(f"target {target['name']} failed: {target.get('statusReasons')}")
        time.sleep(3)
    raise TimeoutError(f"target {target_id} not ready after 3 minutes")


def write_credentials(gateway: dict) -> None:
    """Read the Cognito client back from the gateway's authorizer, so a re-run can rebuild the file."""
    jwt = gateway["authorizerConfiguration"]["customJWTAuthorizer"]
    client_id = jwt["allowedClients"][0]
    user_pool_id = jwt["discoveryUrl"].split("/")[-3]  # .../<pool id>/.well-known/openid-configuration
    cognito = boto3.client("cognito-idp", region_name=REGION)
    client = cognito.describe_user_pool_client(UserPoolId=user_pool_id, ClientId=client_id)["UserPoolClient"]
    domain = cognito.describe_user_pool(UserPoolId=user_pool_id)["UserPool"]["Domain"]
    lines = {
        "PYTHIA_GATEWAY_URL": gateway["gatewayUrl"],
        "PYTHIA_GATEWAY_CLIENT_ID": client_id,
        "PYTHIA_GATEWAY_CLIENT_SECRET": client["ClientSecret"],
        "PYTHIA_GATEWAY_TOKEN_URL": f"https://{domain}.auth.{REGION}.amazoncognito.com/oauth2/token",
        "PYTHIA_GATEWAY_SCOPE": " ".join(client["AllowedOAuthScopes"]),
    }
    CREDENTIALS_FILE.write_text("".join(f"{key}={value}\n" for key, value in lines.items()), encoding="utf-8")
    os.chmod(CREDENTIALS_FILE, 0o600)


if __name__ == "__main__":
    main()
