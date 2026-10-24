"""Create or update the four Pythia tool Lambdas. Safe to re-run after every code change.

    python tools/deploy.py

Uses the AWS credentials of the current shell (Workshop Studio: «Get AWS CLI credentials»).
"""
import io
import json
import os
import time
import zipfile
from pathlib import Path

import boto3
from botocore.exceptions import ClientError

REGION = os.environ.get("AWS_REGION", "us-east-1")
REPO_ROOT = Path(__file__).resolve().parents[1]
ROLE_NAME = "pythia-tools-role"
TAGS = {"team": "pythia"}

# Lambda function name -> module in tools/ that exposes `handler`
FUNCTIONS = {
    "pythia-maturity-score": "maturity_score",
    "pythia-prioritize": "prioritize",
    "pythia-roi-calc": "roi_calc",
    "pythia-kg-query": "kg_query",
}

LAMBDA_TRUST_POLICY = {
    "Version": "2012-10-17",
    "Statement": [{"Effect": "Allow", "Principal": {"Service": "lambda.amazonaws.com"}, "Action": "sts:AssumeRole"}],
}
BASIC_EXECUTION_POLICY = "arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole"
FUNCTION_SETTINGS = {"Runtime": "python3.12", "Timeout": 10, "MemorySize": 256}


def main() -> None:
    role_arn = ensure_execution_role(boto3.client("iam"))
    package = build_package()
    lambda_client = boto3.client("lambda", region_name=REGION)
    for function_name, module in FUNCTIONS.items():
        arn = deploy_function(lambda_client, function_name, f"tools.{module}.handler", package, role_arn)
        print(f"{function_name}: {arn}")


def ensure_execution_role(iam) -> str:
    try:
        role_arn = iam.get_role(RoleName=ROLE_NAME)["Role"]["Arn"]
    except iam.exceptions.NoSuchEntityException:
        role_arn = iam.create_role(
            RoleName=ROLE_NAME,
            AssumeRolePolicyDocument=json.dumps(LAMBDA_TRUST_POLICY),
            Tags=[{"Key": k, "Value": v} for k, v in TAGS.items()],
        )["Role"]["Arn"]
    # Idempotent, so always run: heals a role whose first run died between create and attach.
    iam.attach_role_policy(RoleName=ROLE_NAME, PolicyArn=BASIC_EXECUTION_POLICY)
    return role_arn


def build_package() -> bytes:
    """One zip for all four functions, keeping the repo layout so `tools.<module>` imports and
    kg_query's path to ontology/pythia.json work unchanged inside Lambda."""
    modules = ["__init__", "common", *FUNCTIONS.values()]
    sources = [REPO_ROOT / "tools" / f"{module}.py" for module in modules]
    ontology = REPO_ROOT / "ontology" / "pythia.json"
    if ontology.exists():
        sources.append(ontology)
    else:
        print("note: ontology/pythia.json missing, kg_query will answer 'Ontologie fehlt'")
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in sources:
            archive.write(path, path.relative_to(REPO_ROOT).as_posix())
    return buffer.getvalue()


def deploy_function(lambda_client, name: str, handler: str, package: bytes, role_arn: str) -> str:
    try:
        lambda_client.get_function(FunctionName=name)
    except lambda_client.exceptions.ResourceNotFoundException:
        return _create_function(lambda_client, name, handler, package, role_arn)
    updated = lambda_client.get_waiter("function_updated_v2")
    # Lambda rejects an update while another one is in progress, hence a wait before each.
    updated.wait(FunctionName=name)
    lambda_client.update_function_code(FunctionName=name, ZipFile=package)
    updated.wait(FunctionName=name)
    function = lambda_client.update_function_configuration(FunctionName=name, Handler=handler, **FUNCTION_SETTINGS)
    updated.wait(FunctionName=name)
    return function["FunctionArn"]


def _create_function(lambda_client, name: str, handler: str, package: bytes, role_arn: str) -> str:
    # A freshly created IAM role takes a few seconds before Lambda may assume it.
    for attempt in range(10):
        try:
            function = lambda_client.create_function(
                FunctionName=name,
                Role=role_arn,
                Handler=handler,
                Code={"ZipFile": package},
                Tags=TAGS,
                **FUNCTION_SETTINGS,
            )
            break
        except ClientError as error:
            is_role_not_ready = "cannot be assumed" in str(error)
            if not is_role_not_ready or attempt == 9:
                raise
            time.sleep(3)
    lambda_client.get_waiter("function_active_v2").wait(FunctionName=name)
    return function["FunctionArn"]


if __name__ == "__main__":
    main()
