"""Offline structural and policy checks for the rendered Kubernetes resources."""

from pathlib import Path
import subprocess
import yaml
from kubernetes_validate import validate

root = Path(__file__).resolve().parents[1]
render = subprocess.check_output(
    ["kubectl", "kustomize", str(root / "deploy" / "kubernetes")], text=True
)
objects = list(yaml.safe_load_all(render))
for item in objects:
    validate(item, desired_version="1.34.0", strict=True)
    if item["kind"] != "Namespace":
        assert item["metadata"]["namespace"] == "aiops"


def one(kind):
    (value,) = [doc for doc in objects if doc["kind"] == kind]
    return value


assert one("Namespace")["metadata"]["labels"]["pod-security.kubernetes.io/enforce"] == "restricted"
config = one("ConfigMap")["data"]
assert config["AUTH_MODE"] == "sso" and config["LEGACY_OPERATOR"] == "false"
assert config["ALLOW_CHAOS"] == "false" and config["REQUIRE_AUTH_FOR_MUTATIONS"] == "true"
assert config["PUBLIC_ORIGIN"] == "https://" + one("Ingress")["spec"]["tls"][0]["hosts"][0]
assert one("Service")["spec"]["type"] == "ClusterIP"
assert len([item for item in objects if item["kind"] == "NetworkPolicy"]) == 2
deployment = one("Deployment")["spec"]
assert config["REPLICA_MODE"] == "true" and deployment["replicas"] == 3
assert deployment["strategy"]["rollingUpdate"] == {"maxUnavailable": 0, "maxSurge": 1}
assert deployment["template"]["spec"]["topologySpreadConstraints"][0]["minDomains"] == 3
budget = one("PodDisruptionBudget")["spec"]
assert budget["minAvailable"] == 2 and budget["selector"] == deployment["selector"]
assert one("Job")["metadata"]["name"].endswith("cc712e0e621f")
for kind in ["Deployment", "Job"]:
    pod = one(kind)["spec"]["template"]["spec"]
    assert not pod["automountServiceAccountToken"] and pod["securityContext"]["runAsNonRoot"]
    container = pod["containers"][0]
    security = container["securityContext"]
    assert security["readOnlyRootFilesystem"] and not security["allowPrivilegeEscalation"]
    assert security["capabilities"]["drop"] == ["ALL"]
    expected = "workspace-migration" if kind == "Job" else "workspace-runtime"
    assert all(v["valueFrom"]["secretKeyRef"]["name"] == expected for v in container["env"])
    if kind == "Deployment":
        assert container["readinessProbe"]["httpGet"]["path"] == "/ready"
        assert container["livenessProbe"]["httpGet"]["path"] == "/health"
print(f"Validated {len(objects)} Kubernetes resources and release constraints")
