import deploy_aws

IMAGE = "123.dkr.ecr.us-east-1.amazonaws.com/pythia-frontend:latest"
ARN = "arn:aws:bedrock-agentcore:us-east-1:123:runtime/pythia_agent-abc"


def test_boot_script_pulls_the_image_on_every_start_and_passes_the_runtime(monkeypatch):
    monkeypatch.delenv("PYTHIA_USE_MOCK", raising=False)
    script = deploy_aws.user_data(IMAGE, ARN)
    assert f"ExecStartPre=/usr/bin/docker pull {IMAGE}" in script
    assert f"-e PYTHIA_RUNTIME_ARN={ARN}" in script
    assert "-e PYTHIA_USE_MOCK=1" in script
    assert "systemctl enable --now docker pythia-frontend" in script


def test_instance_may_only_call_the_given_runtime():
    statements = deploy_aws.instance_policy("arn:aws:ecr:us-east-1:123:repository/pythia-frontend", ARN)["Statement"]
    invoke = next(s for s in statements if s["Action"] == "bedrock-agentcore:InvokeAgentRuntime")
    assert invoke["Resource"] == [ARN, f"{ARN}/*"]


def test_cloudfront_serves_https_from_the_http_origin_without_caching():
    config = deploy_aws.distribution_config("ec2-1-2-3-4.compute-1.amazonaws.com")
    behavior = config["DefaultCacheBehavior"]
    assert config["Origins"]["Items"][0]["CustomOriginConfig"]["OriginProtocolPolicy"] == "http-only"
    assert behavior["ViewerProtocolPolicy"] == "redirect-to-https"
    assert (behavior["CachePolicyId"], behavior["OriginRequestPolicyId"]) == (
        deploy_aws.CACHING_DISABLED_POLICY, deploy_aws.ALL_VIEWER_POLICY)
