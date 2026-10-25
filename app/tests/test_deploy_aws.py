import boto3
from botocore.stub import Stubber

import deploy_aws

IMAGE = "123.dkr.ecr.us-east-1.amazonaws.com/pythia-frontend:latest"
ARN = "arn:aws:bedrock-agentcore:us-east-1:123:runtime/pythia_agent-abc"


def test_boot_script_pulls_the_image_on_every_start_and_passes_the_runtime(monkeypatch):
    monkeypatch.delenv("PYTHIA_USE_MOCK", raising=False)
    script = deploy_aws.user_data(IMAGE, ARN, "us-east-1_pool", "abc123client")
    assert f"ExecStartPre=/usr/bin/docker pull {IMAGE}" in script
    assert f"-e PYTHIA_RUNTIME_ARN={ARN}" in script
    assert "-e PYTHIA_USER_POOL_ID=us-east-1_pool -e PYTHIA_USER_POOL_CLIENT_ID=abc123client" in script
    assert "-e PYTHIA_USE_MOCK=1" in script
    assert "systemctl enable --now docker pythia-frontend" in script


TABLE_ARN = "arn:aws:dynamodb:us-east-1:123:table/pythia-fragebogen"
POOL_ARN = "arn:aws:cognito-idp:us-east-1:123:userpool/us-east-1_pool"


def test_instance_may_only_call_the_given_runtime():
    statements = deploy_aws.instance_policy(
        "arn:aws:ecr:us-east-1:123:repository/pythia-frontend", ARN, TABLE_ARN, POOL_ARN)["Statement"]
    invoke = next(s for s in statements if s["Action"] == "bedrock-agentcore:InvokeAgentRuntime")
    assert invoke["Resource"] == [ARN, f"{ARN}/*"]


def test_instance_may_only_read_and_write_fragebogen_progress():
    statements = deploy_aws.instance_policy(
        "arn:aws:ecr:us-east-1:123:repository/pythia-frontend", ARN, TABLE_ARN, POOL_ARN)["Statement"]
    dynamo = next(s for s in statements if "dynamodb:PutItem" in s["Action"])
    assert dynamo == {"Effect": "Allow", "Action": ["dynamodb:GetItem", "dynamodb:PutItem"], "Resource": TABLE_ARN}


def test_instance_may_only_confirm_accounts_of_its_user_pool():
    statements = deploy_aws.instance_policy(
        "arn:aws:ecr:us-east-1:123:repository/pythia-frontend", ARN, TABLE_ARN, POOL_ARN)["Statement"]
    cognito = [s for s in statements if str(s["Action"]).startswith("cognito-idp")]
    assert cognito == [{"Effect": "Allow", "Action": "cognito-idp:AdminConfirmSignUp", "Resource": POOL_ARN}]


def test_dockerfile_names_the_table_the_deploy_creates():
    dockerfile = (deploy_aws.REPO_ROOT / "app" / "Dockerfile").read_text(encoding="utf-8")
    assert f"ENV PYTHIA_FRAGEBOGEN_TABLE={deploy_aws.TABLE_NAME}" in dockerfile


def test_cloudfront_serves_https_from_the_http_origin_without_caching():
    config = deploy_aws.distribution_config("ec2-1-2-3-4.compute-1.amazonaws.com")
    behavior = config["DefaultCacheBehavior"]
    assert config["Origins"]["Items"][0]["CustomOriginConfig"]["OriginProtocolPolicy"] == "http-only"
    assert behavior["ViewerProtocolPolicy"] == "redirect-to-https"
    assert (behavior["CachePolicyId"], behavior["OriginRequestPolicyId"]) == (
        deploy_aws.CACHING_DISABLED_POLICY, deploy_aws.ALL_VIEWER_POLICY)


def test_user_pool_and_client_are_created_once_and_reused():
    cognito = boto3.client("cognito-idp", region_name="us-east-1", aws_access_key_id="x", aws_secret_access_key="x")
    with Stubber(cognito) as stubber:
        stubber.add_response("list_user_pools", {"UserPools": []}, {"MaxResults": 60})
        stubber.add_response("create_user_pool", {"UserPool": {"Id": "us-east-1_pool"}})
        stubber.add_response("list_user_pool_clients", {"UserPoolClients": []},
                             {"UserPoolId": "us-east-1_pool", "MaxResults": 60})
        stubber.add_response("create_user_pool_client", {"UserPoolClient": {"ClientId": "abc123client"}})
        stubber.add_response("describe_user_pool", {"UserPool": {"Arn": POOL_ARN}}, {"UserPoolId": "us-east-1_pool"})
        assert deploy_aws.ensure_user_pool(cognito) == ("us-east-1_pool", POOL_ARN, "abc123client")

        stubber.add_response("list_user_pools", {"UserPools": [{"Id": "us-east-1_pool", "Name": "pythia-frontend"}]})
        stubber.add_response("list_user_pool_clients", {"UserPoolClients": [
            {"ClientId": "abc123client", "ClientName": "pythia-frontend", "UserPoolId": "us-east-1_pool"}]})
        stubber.add_response("describe_user_pool", {"UserPool": {"Arn": POOL_ARN}})
        assert deploy_aws.ensure_user_pool(cognito) == ("us-east-1_pool", POOL_ARN, "abc123client")
        stubber.assert_no_pending_responses()


def test_demo_account_survives_a_re_run_and_gets_a_permanent_password():
    cognito = boto3.client("cognito-idp", region_name="us-east-1", aws_access_key_id="x", aws_secret_access_key="x")
    pool = {"UserPoolId": "us-east-1_pool"}
    user = {**pool, "Username": deploy_aws.DEMO_EMAIL}
    with Stubber(cognito) as stubber:
        stubber.add_client_error("admin_create_user", "UsernameExistsException")
        stubber.add_response("admin_set_user_password", {}, {**user, "Password": "secret-123", "Permanent": True})
        stubber.add_client_error("create_group", "GroupExistsException")
        stubber.add_response("admin_add_user_to_group", {}, {**user, "GroupName": "admin"})
        deploy_aws.ensure_demo_account(cognito, "us-east-1_pool", "secret-123")
        stubber.assert_no_pending_responses()
