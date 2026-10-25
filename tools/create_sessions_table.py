"""Create the DynamoDB table `pythia-sessions` for the Arbeitsstand of the Pythia-Team (issue #58).

    python tools/create_sessions_table.py

One item per artefact of a consultation: partition key `session_id`, sort key `artefakt`
(agents/team/arbeitsstand.py). Gives the AgentCore runtime role from agents/.bedrock_agentcore.yaml
PutItem and Query on this table only. Safe to re-run: an existing table is kept, the policy is rewritten.
Uses the AWS credentials of the current shell. The runtime then needs PYTHIA_SESSIONS_TABLE=pythia-sessions.
"""
import json
import re

import boto3

from deploy import REGION, REPO_ROOT, TAGS

TABLE_NAME = "pythia-sessions"
POLICY_NAME = "pythia-sessions-access"
AGENT_CONFIG = REPO_ROOT / "agents" / ".bedrock_agentcore.yaml"


def main() -> None:
    table_arn = ensure_table(boto3.client("dynamodb", region_name=REGION))
    role = runtime_role_name()
    allow_runtime(boto3.client("iam"), role, table_arn)
    print(f"{TABLE_NAME}: {table_arn}\nruntime role {role}: PutItem, Query\n"
          f"set PYTHIA_SESSIONS_TABLE={TABLE_NAME} for the runtime")


def ensure_table(dynamodb) -> str:
    try:
        return dynamodb.describe_table(TableName=TABLE_NAME)["Table"]["TableArn"]
    except dynamodb.exceptions.ResourceNotFoundException:
        pass
    table = dynamodb.create_table(
        TableName=TABLE_NAME,
        AttributeDefinitions=[{"AttributeName": "session_id", "AttributeType": "S"},
                              {"AttributeName": "artefakt", "AttributeType": "S"}],
        KeySchema=[{"AttributeName": "session_id", "KeyType": "HASH"},
                   {"AttributeName": "artefakt", "KeyType": "RANGE"}],
        BillingMode="PAY_PER_REQUEST",
        Tags=[{"Key": k, "Value": v} for k, v in TAGS.items()],
    )["TableDescription"]
    dynamodb.get_waiter("table_exists").wait(TableName=TABLE_NAME)
    return table["TableArn"]


def runtime_role_name() -> str:
    """The runtime's execution role, e.g. AmazonBedrockAgentCoreSDKRuntime-us-east-1-…, from the agent config."""
    match = re.search(r"execution_role: arn:aws:iam::\d+:role/(\S+)", AGENT_CONFIG.read_text(encoding="utf-8"))
    if not match:
        raise SystemExit(f"no execution_role in {AGENT_CONFIG}")
    return match.group(1)


def allow_runtime(iam, role: str, table_arn: str) -> None:
    policy = {"Version": "2012-10-17", "Statement": [
        {"Effect": "Allow", "Action": ["dynamodb:PutItem", "dynamodb:Query"], "Resource": table_arn}]}
    iam.put_role_policy(RoleName=role, PolicyName=POLICY_NAME, PolicyDocument=json.dumps(policy))


if __name__ == "__main__":
    main()
