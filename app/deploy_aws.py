"""Deploy the Streamlit frontend to AWS: one EC2 instance on port 80, HTTPS via CloudFront. Safe to re-run.

    python app/deploy_aws.py

Run from a checkout of main. Needs Docker, the workshop AWS credentials in the shell and PYTHIA_RUNTIME_ARN.
Also creates the DynamoDB table for the Methoden-Fragebogen progress (app/answer_store.py) and the Cognito user
pool for the company accounts (app/auth.py) if they are missing.
A re-run pushes a new image and reboots the instance, which pulls the image on every boot, so the URL stays.
The instance is replaced only when its settings (runtime ARN, start mode, user pool) change; CloudFront then
follows it.

With PYTHIA_DEMO_PASSWORD set, it also keeps a fixed demo login (group «admin») in that pool. To create or reset
only the demo login, without a redeploy:

    PYTHIA_DEMO_PASSWORD=... python app/deploy_aws.py --demo-login
"""
import base64
import json
import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import boto3
from botocore.exceptions import ClientError

REGION = os.environ.get("AWS_REGION", "us-east-1")
REPO_ROOT = Path(__file__).resolve().parents[1]
NAME = "pythia-frontend"  # ECR repository, IAM role and instance profile, security group, instance tag
TAGS = [{"Key": "team", "Value": "pythia"}]
AMI_PARAMETER = "/aws/service/ami-amazon-linux-latest/al2023-ami-kernel-default-x86_64"
INSTANCE_TYPE = "t3.small"
# Progress of the Methoden-Fragebogen; app/Dockerfile passes the same name as PYTHIA_FRAGEBOGEN_TABLE.
TABLE_NAME = "pythia-fragebogen"
# Company accounts: sign-in with email and a password of 8 characters or more; the company name is a custom
# attribute. No email code: the app confirms new accounts itself (app/auth.py).
PASSWORD_POLICY = {"MinimumLength": 8, "RequireUppercase": False, "RequireLowercase": False, "RequireNumbers": False,
                   "RequireSymbols": False}
# Demo login for pitches: an ordinary company account, in the Cognito group «admin».
DEMO_EMAIL = os.environ.get("PYTHIA_DEMO_EMAIL", "demo@pythia.ch")
DEMO_COMPANY = os.environ.get("PYTHIA_DEMO_COMPANY", "Demo AG")
ADMIN_GROUP = "admin"
LIVE_STATES = ["pending", "running"]
# AWS managed CloudFront policies: no caching (a live app), and all viewer headers incl. Host, because Streamlit
# rejects a WebSocket whose Origin does not match Host.
CACHING_DISABLED_POLICY = "4135ea2d-6df8-44a3-9df3-4b5a84be39ad"
ALL_VIEWER_POLICY = "216adef6-5c7f-47e4-b989-5492eafa07d3"

EC2_TRUST_POLICY = {
    "Version": "2012-10-17",
    "Statement": [{"Effect": "Allow", "Principal": {"Service": "ec2.amazonaws.com"}, "Action": "sts:AssumeRole"}],
}


def main() -> None:
    if "--demo-login" in sys.argv[1:]:
        create_demo_login()
        return
    runtime_arn = os.environ.get("PYTHIA_RUNTIME_ARN")
    if not runtime_arn:
        raise SystemExit("PYTHIA_RUNTIME_ARN is missing: export it (value in app/.env)")
    image, repository_arn = push_image(boto3.client("ecr", region_name=REGION))
    table_arn = ensure_table(boto3.client("dynamodb", region_name=REGION))
    cognito = boto3.client("cognito-idp", region_name=REGION)
    pool_id, pool_arn, client_id = ensure_user_pool(cognito)
    if os.environ.get("PYTHIA_DEMO_PASSWORD"):
        ensure_demo_account(cognito, pool_id, os.environ["PYTHIA_DEMO_PASSWORD"])
    ensure_instance_profile(boto3.client("iam"), instance_policy(repository_arn, runtime_arn, table_arn, pool_arn))
    ec2 = boto3.client("ec2", region_name=REGION)
    origin = deploy_instance(ec2, ensure_security_group(ec2), user_data(image, runtime_arn, pool_id, client_id))
    url = ensure_distribution(boto3.client("cloudfront"), origin.removeprefix("http://"))
    if not _wait_for_health(url, healthy=True, timeout_s=900):
        raise SystemExit(f"{url} not healthy after 15 min (origin {origin} is)")
    print(f"{NAME}: {url} (origin {origin})")


def push_image(ecr) -> tuple[str, str]:
    """Build app/Dockerfile from the repo root and push it as :latest; returns image URI and repository ARN."""
    try:
        repository = ecr.create_repository(repositoryName=NAME, tags=TAGS)["repository"]
    except ecr.exceptions.RepositoryAlreadyExistsException:
        repository = ecr.describe_repositories(repositoryNames=[NAME])["repositories"][0]
    image = f"{repository['repositoryUri']}:latest"
    token = ecr.get_authorization_token()["authorizationData"][0]["authorizationToken"]
    user, password = base64.b64decode(token).decode().split(":", 1)
    _docker("login", "-u", user, "--password-stdin", image.split("/")[0], stdin=password)
    _docker("build", "--platform", "linux/amd64", "-f", "app/Dockerfile", "-t", image, ".")
    _docker("push", image)
    return image, repository["repositoryArn"]


def _docker(*args: str, stdin: str | None = None) -> None:
    subprocess.run(["docker", *args], cwd=REPO_ROOT, input=stdin, text=True, check=True)


def ensure_table(dynamodb) -> str:
    """On-demand table keyed by fall_id; returns its ARN."""
    try:
        dynamodb.create_table(
            TableName=TABLE_NAME, BillingMode="PAY_PER_REQUEST", Tags=TAGS,
            AttributeDefinitions=[{"AttributeName": "fall_id", "AttributeType": "S"}],
            KeySchema=[{"AttributeName": "fall_id", "KeyType": "HASH"}])
        dynamodb.get_waiter("table_exists").wait(TableName=TABLE_NAME)
    except dynamodb.exceptions.ResourceInUseException:
        pass
    return dynamodb.describe_table(TableName=TABLE_NAME)["Table"]["TableArn"]


def ensure_user_pool(cognito) -> tuple[str, str, str]:
    """User pool and app client named pythia-frontend; returns pool ID, pool ARN and client ID. The app client
    has no secret and allows password sign-in."""
    pools = cognito.get_paginator("list_user_pools").paginate(MaxResults=60)
    pool_id = next((pool["Id"] for page in pools for pool in page["UserPools"] if pool["Name"] == NAME), None)
    if pool_id is None:
        pool_id = cognito.create_user_pool(
            PoolName=NAME, UsernameAttributes=["email"],
            Policies={"PasswordPolicy": PASSWORD_POLICY}, UserPoolTags={tag["Key"]: tag["Value"] for tag in TAGS},
            Schema=[{"Name": "company", "AttributeDataType": "String", "Mutable": True,
                     "StringAttributeConstraints": {"MinLength": "1", "MaxLength": "200"}}],
        )["UserPool"]["Id"]
    clients = cognito.get_paginator("list_user_pool_clients").paginate(UserPoolId=pool_id, MaxResults=60)
    client_id = next((c["ClientId"] for page in clients for c in page["UserPoolClients"] if c["ClientName"] == NAME),
                     None)
    if client_id is None:
        client_id = cognito.create_user_pool_client(
            UserPoolId=pool_id, ClientName=NAME, GenerateSecret=False, PreventUserExistenceErrors="ENABLED",
            ExplicitAuthFlows=["ALLOW_USER_PASSWORD_AUTH", "ALLOW_REFRESH_TOKEN_AUTH"],
        )["UserPoolClient"]["ClientId"]
    return pool_id, cognito.describe_user_pool(UserPoolId=pool_id)["UserPool"]["Arn"], client_id


def create_demo_login() -> None:
    password = os.environ.get("PYTHIA_DEMO_PASSWORD")
    if not password:
        raise SystemExit("PYTHIA_DEMO_PASSWORD is missing: export the demo password (8 characters or more)")
    cognito = boto3.client("cognito-idp", region_name=REGION)
    ensure_demo_account(cognito, ensure_user_pool(cognito)[0], password)
    print(f"demo login: {DEMO_EMAIL} ({DEMO_COMPANY}), group {ADMIN_GROUP}")


def ensure_demo_account(cognito, pool_id: str, password: str) -> None:
    """Fixed demo login in the group «admin»; a re-run sets the password again, so the env value always works."""
    try:
        cognito.admin_create_user(
            UserPoolId=pool_id, Username=DEMO_EMAIL, MessageAction="SUPPRESS",
            UserAttributes=[{"Name": "email", "Value": DEMO_EMAIL}, {"Name": "email_verified", "Value": "true"},
                            {"Name": "custom:company", "Value": DEMO_COMPANY}])
    except cognito.exceptions.UsernameExistsException:
        pass
    # Permanent: otherwise Cognito asks for a new password at the first sign-in, a challenge app/auth.py rejects
    cognito.admin_set_user_password(UserPoolId=pool_id, Username=DEMO_EMAIL, Password=password, Permanent=True)
    try:
        cognito.create_group(UserPoolId=pool_id, GroupName=ADMIN_GROUP)
    except cognito.exceptions.GroupExistsException:
        pass
    cognito.admin_add_user_to_group(UserPoolId=pool_id, Username=DEMO_EMAIL, GroupName=ADMIN_GROUP)


def instance_policy(repository_arn: str, runtime_arn: str, table_arn: str, pool_arn: str) -> dict:
    """The instance may pull its image, call the Pythia runtime, transcribe dictation, read and write
    Fragebogen progress and confirm new company accounts, nothing else."""
    return {
        "Version": "2012-10-17",
        "Statement": [
            {"Effect": "Allow", "Action": "ecr:GetAuthorizationToken", "Resource": "*"},
            {"Effect": "Allow", "Action": ["ecr:BatchGetImage", "ecr:GetDownloadUrlForLayer"],
             "Resource": repository_arn},
            {"Effect": "Allow", "Action": "bedrock-agentcore:InvokeAgentRuntime",
             "Resource": [runtime_arn, f"{runtime_arn}/*"]},
            # Dictation in the chat (issue #50); Transcribe streaming has no resource-level permissions.
            {"Effect": "Allow", "Action": "transcribe:StartStreamTranscription", "Resource": "*"},
            {"Effect": "Allow", "Action": ["dynamodb:GetItem", "dynamodb:PutItem"], "Resource": table_arn},
            {"Effect": "Allow", "Action": "cognito-idp:AdminConfirmSignUp", "Resource": pool_arn},
        ],
    }


def ensure_instance_profile(iam, policy: dict) -> None:
    try:
        iam.create_role(RoleName=NAME, AssumeRolePolicyDocument=json.dumps(EC2_TRUST_POLICY), Tags=TAGS)
    except iam.exceptions.EntityAlreadyExistsException:
        pass
    # Idempotent, so always run: picks up a changed runtime ARN.
    iam.put_role_policy(RoleName=NAME, PolicyName=NAME, PolicyDocument=json.dumps(policy))
    try:
        iam.create_instance_profile(InstanceProfileName=NAME, Tags=TAGS)
    except iam.exceptions.EntityAlreadyExistsException:
        pass
    if not iam.get_instance_profile(InstanceProfileName=NAME)["InstanceProfile"]["Roles"]:
        iam.add_role_to_instance_profile(InstanceProfileName=NAME, RoleName=NAME)


def ensure_security_group(ec2) -> str:
    """HTTP from anywhere: the app is a public demo, AWS access stays behind the instance role."""
    groups = ec2.describe_security_groups(Filters=[{"Name": "group-name", "Values": [NAME]}])["SecurityGroups"]
    if groups:
        return groups[0]["GroupId"]
    vpc = ec2.describe_vpcs(Filters=[{"Name": "is-default", "Values": ["true"]}])["Vpcs"][0]["VpcId"]
    group = ec2.create_security_group(GroupName=NAME, Description="Pythia frontend HTTP", VpcId=vpc)["GroupId"]
    ec2.authorize_security_group_ingress(GroupId=group, IpPermissions=[
        {"IpProtocol": "tcp", "FromPort": 80, "ToPort": 80, "IpRanges": [{"CidrIp": "0.0.0.0/0"}]}])
    return group


def user_data(image: str, runtime_arn: str, pool_id: str, client_id: str) -> str:
    """Boot script: a systemd unit that logs in to ECR and pulls the latest image on every start."""
    registry = image.split("/")[0]
    use_mock = os.environ.get("PYTHIA_USE_MOCK", "1")  # start value of the header switch, 1 = demo mode
    return f"""#!/bin/bash
dnf install -y docker
cat > /etc/systemd/system/{NAME}.service <<'UNIT'
[Unit]
Description=Pythia frontend, pulls the latest image on every start
After=docker.service network-online.target
Requires=docker.service
Wants=network-online.target

[Service]
ExecStartPre=/bin/sh -c 'aws ecr get-login-password --region {REGION} | docker login -u AWS --password-stdin {registry}'
ExecStartPre=/usr/bin/docker pull {image}
ExecStartPre=-/usr/bin/docker rm -f {NAME}
ExecStart=/usr/bin/docker run --name {NAME} -p 80:8501 -e AWS_REGION={REGION} -e PYTHIA_RUNTIME_ARN={runtime_arn} \\
  -e PYTHIA_USE_MOCK={use_mock} -e PYTHIA_USER_POOL_ID={pool_id} -e PYTHIA_USER_POOL_CLIENT_ID={client_id} {image}
Restart=always
RestartSec=5
TimeoutStartSec=300

[Install]
WantedBy=multi-user.target
UNIT
systemctl daemon-reload
systemctl enable --now docker {NAME}
"""


def deploy_instance(ec2, security_group: str, script: str) -> str:
    """Reboot the instance whose boot script matches, else launch a new one; stale ones are terminated."""
    instances = [instance for reservation in ec2.describe_instances(Filters=[
        {"Name": "tag:Name", "Values": [NAME]}, {"Name": "instance-state-name", "Values": LIVE_STATES},
    ])["Reservations"] for instance in reservation["Instances"]]
    current = next((i["InstanceId"] for i in instances if _boot_script(ec2, i["InstanceId"]) == script), None)
    if current:
        url = _url(ec2, current)
        ec2.reboot_instances(InstanceIds=[current])
        if not _wait_for_health(url, healthy=False, timeout_s=120):  # else the old container passes the check below
            raise SystemExit(f"{current} did not go down after the reboot, nothing deployed")
    else:
        current = _launch(ec2, security_group, script)
        url = _url(ec2, current)
    if not _wait_for_health(url, healthy=True, timeout_s=600):
        raise SystemExit(f"{url} not healthy after 10 min, check the instance's console output")
    # Only now: a failed replacement leaves the old instance serving.
    stale = [i["InstanceId"] for i in instances if i["InstanceId"] != current]
    if stale:
        ec2.terminate_instances(InstanceIds=stale)
    return url


def ensure_distribution(cloudfront, origin: str) -> str:
    """HTTPS in front of the instance, which only speaks HTTP; points an existing distribution at a new origin."""
    pages = cloudfront.get_paginator("list_distributions").paginate()
    summaries = (s for page in pages for s in page["DistributionList"].get("Items", []))
    summary = next((s for s in summaries if s["Comment"] == NAME), None)
    if summary is None:
        created = cloudfront.create_distribution(DistributionConfig=distribution_config(origin))["Distribution"]
        return f"https://{created['DomainName']}"
    if summary["Origins"]["Items"][0]["DomainName"] != origin:
        current = cloudfront.get_distribution_config(Id=summary["Id"])
        config = current["DistributionConfig"]
        config["Origins"]["Items"][0]["DomainName"] = origin
        cloudfront.update_distribution(Id=summary["Id"], IfMatch=current["ETag"], DistributionConfig=config)
    return f"https://{summary['DomainName']}"


def distribution_config(origin: str) -> dict:
    methods = ["GET", "HEAD", "OPTIONS", "PUT", "POST", "PATCH", "DELETE"]
    return {
        "CallerReference": f"{NAME}-{time.time_ns()}",
        "Comment": NAME,  # how a re-run finds the distribution
        "Enabled": True,
        "PriceClass": "PriceClass_100",
        "Origins": {"Quantity": 1, "Items": [{
            "Id": NAME, "DomainName": origin,
            "CustomOriginConfig": {"HTTPPort": 80, "HTTPSPort": 443, "OriginProtocolPolicy": "http-only"},
        }]},
        "DefaultCacheBehavior": {
            "TargetOriginId": NAME,
            "ViewerProtocolPolicy": "redirect-to-https",
            "AllowedMethods": {"Quantity": len(methods), "Items": methods,
                               "CachedMethods": {"Quantity": 2, "Items": ["GET", "HEAD"]}},
            "CachePolicyId": CACHING_DISABLED_POLICY,
            "OriginRequestPolicyId": ALL_VIEWER_POLICY,
            "Compress": True,
        },
    }


def _boot_script(ec2, instance_id: str) -> str:
    value = ec2.describe_instance_attribute(InstanceId=instance_id, Attribute="userData")["UserData"].get("Value")
    return base64.b64decode(value).decode() if value else ""


def _launch(ec2, security_group: str, script: str) -> str:
    ami = boto3.client("ssm", region_name=REGION).get_parameter(Name=AMI_PARAMETER)["Parameter"]["Value"]
    # A freshly created instance profile takes a few seconds before EC2 accepts it.
    for attempt in range(10):
        try:
            instance = ec2.run_instances(
                ImageId=ami, InstanceType=INSTANCE_TYPE, MinCount=1, MaxCount=1,
                SecurityGroupIds=[security_group], IamInstanceProfile={"Name": NAME}, UserData=script,
                MetadataOptions={"HttpTokens": "required", "HttpPutResponseHopLimit": 2},  # 2 hops: from the container
                TagSpecifications=[{"ResourceType": "instance", "Tags": [{"Key": "Name", "Value": NAME}, *TAGS]}],
            )["Instances"][0]["InstanceId"]
            break
        except ClientError as error:
            if "iamInstanceProfile" not in str(error) or attempt == 9:
                raise
            time.sleep(3)
    ec2.get_waiter("instance_running").wait(InstanceIds=[instance])
    return instance


def _url(ec2, instance_id: str) -> str:
    instance = ec2.describe_instances(InstanceIds=[instance_id])["Reservations"][0]["Instances"][0]
    return f"http://{instance['PublicDnsName']}"


def _wait_for_health(url: str, healthy: bool, timeout_s: int) -> bool:
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(f"{url}/_stcore/health", timeout=5) as response:
                is_healthy = response.status == 200
        except OSError:
            is_healthy = False
        if is_healthy == healthy:
            return True
        time.sleep(5)
    return False


if __name__ == "__main__":
    main()
