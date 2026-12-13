"""离线检查 k8s/ 目录里的配置「互相对不对得上」。

为什么需要它？
  yaml 写错一个字段名，kubectl apply 会直接报错，这种错好发现；
  真正坑人的是「每个文件单独看都对，合起来对不上」：
    - Service 的 selector 写成 app: product，Pod 的标签是 app: product-java，结果 Service 后面一个 Pod 都没有；
    - targetPort 写 8081，容器实际听 8080，请求全部连接被拒；
    - 忘了写 resources.requests.cpu，HPA 一直显示 <unknown>，大促时根本不扩容。
  这些 apply 时都不报错，上线后才出问题。这个脚本在没有集群的情况下就把它们查出来。

用法：
  python scripts/check_k8s.py            # 检查 k8s/ 目录
  python scripts/check_k8s.py --self-test  # 故意改坏几处，确认脚本真能查出来
"""

import copy
import pathlib
import sys

import yaml

ROOT = pathlib.Path(__file__).resolve().parent.parent
K8S_DIR = ROOT / "k8s"

# 应用自己的优雅停机最长时间（Java：spring.lifecycle.timeout-per-shutdown-phase；Python：--timeout-graceful-shutdown）
APP_SHUTDOWN_SECONDS = 20


def load_docs(directory: pathlib.Path) -> list[dict]:
    kustom = yaml.safe_load((directory / "kustomization.yaml").read_text(encoding="utf-8"))
    docs = []
    for name in kustom["resources"]:
        for doc in yaml.safe_load_all((directory / name).read_text(encoding="utf-8")):
            if doc:
                doc["_file"] = name
                docs.append(doc)
    return docs


def check(docs: list[dict]) -> list[str]:
    """返回发现的问题列表，空列表表示全部通过。同时打印每一项检查结果。"""
    problems: list[str] = []

    def ok(cond: bool, msg: str):
        print(("  ✔ " if cond else "  ✘ ") + msg)
        if not cond:
            problems.append(msg)

    by_kind: dict[str, dict[str, dict]] = {}
    for d in docs:
        by_kind.setdefault(d["kind"], {})[d["metadata"]["name"]] = d

    namespaces = set(by_kind.get("Namespace", {}))
    configmaps = by_kind.get("ConfigMap", {})
    secrets = by_kind.get("Secret", {})
    deployments = by_kind.get("Deployment", {})
    services = by_kind.get("Service", {})

    print("【1】命名空间")
    for d in docs:
        if d["kind"] == "Namespace":
            continue
        ns = d["metadata"].get("namespace")
        ok(ns in namespaces, f"{d['kind']}/{d['metadata']['name']} 的命名空间 {ns} 已定义")

    print("【2】Deployment")
    for name, dep in deployments.items():
        spec = dep["spec"]
        pod = spec["template"]
        pod_labels = pod["metadata"].get("labels", {})
        selector = spec["selector"]["matchLabels"]
        ok(selector.items() <= pod_labels.items(), f"{name}: selector {selector} 能匹配上 Pod 模板的标签")

        grace = pod["spec"].get("terminationGracePeriodSeconds", 30)
        for c in pod["spec"]["containers"]:
            cname = f"{name}/{c['name']}"
            image = c["image"]
            tag = image.rsplit(":", 1)[1] if ":" in image.split("/")[-1] else None
            ok(tag not in (None, "latest"), f"{cname}: 镜像 {image} 写了明确的版本号")

            res = c.get("resources", {})
            for kind in ("requests", "limits"):
                for r in ("cpu", "memory"):
                    ok(r in res.get(kind, {}), f"{cname}: 设置了 resources.{kind}.{r}")

            port_names = {p.get("name") for p in c.get("ports", [])}
            port_nums = {p["containerPort"] for p in c.get("ports", [])}
            for probe in ("startupProbe", "readinessProbe", "livenessProbe"):
                p = c.get(probe)
                ok(p is not None, f"{cname}: 配置了 {probe}")
                if p and "httpGet" in p:
                    port = p["httpGet"]["port"]
                    ok(port in port_names or port in port_nums, f"{cname}: {probe} 的端口 {port} 是容器声明过的端口")

            # 启动探针给的总时间要够应用启动；存活探针不能和就绪探针查同一个「会因为预热失败」的地址
            sp = c.get("startupProbe", {})
            budget = sp.get("periodSeconds", 10) * sp.get("failureThreshold", 3)
            ok(budget >= 30, f"{cname}: 启动探针给了 {budget} 秒启动时间（至少 30 秒）")
            live_path = c.get("livenessProbe", {}).get("httpGet", {}).get("path")
            ready_path = c.get("readinessProbe", {}).get("httpGet", {}).get("path")
            ok(live_path != ready_path, f"{cname}: 存活探针和就绪探针查的是不同的地址")

            pre_stop = 0
            cmd = c.get("lifecycle", {}).get("preStop", {}).get("exec", {}).get("command", [])
            if len(cmd) == 2 and cmd[0] == "sleep":
                pre_stop = int(cmd[1])
            ok(grace > pre_stop + APP_SHUTDOWN_SECONDS,
               f"{cname}: terminationGracePeriodSeconds({grace}) > preStop({pre_stop}) + 应用停机({APP_SHUTDOWN_SECONDS})")

            for src in c.get("envFrom", []):
                if "configMapRef" in src:
                    ref = src["configMapRef"]["name"]
                    ok(ref in configmaps, f"{cname}: 引用的 ConfigMap {ref} 存在")
                if "secretRef" in src:
                    ref = src["secretRef"]["name"]
                    ok(ref in secrets, f"{cname}: 引用的 Secret {ref} 存在")

    print("【3】Service")
    for name, svc in services.items():
        sel = svc["spec"]["selector"]
        targets = [d for d in deployments.values()
                   if sel.items() <= d["spec"]["template"]["metadata"]["labels"].items()]
        ok(len(targets) > 0, f"{name}: selector {sel} 至少匹配到一个 Deployment 的 Pod")
        for p in svc["spec"]["ports"]:
            tp = p.get("targetPort", p["port"])
            found = any(tp in {cp.get("name") for cp in c.get("ports", [])} | {cp["containerPort"] for cp in c.get("ports", [])}
                        for d in targets for c in d["spec"]["template"]["spec"]["containers"])
            ok(found, f"{name}: targetPort {tp} 对应 Pod 里真实存在的端口")

    print("【4】HPA")
    for name, hpa in by_kind.get("HorizontalPodAutoscaler", {}).items():
        spec = hpa["spec"]
        target = spec["scaleTargetRef"]["name"]
        dep = deployments.get(target)
        ok(dep is not None, f"{name}: 要扩缩的 Deployment {target} 存在")
        ok(spec["minReplicas"] <= spec["maxReplicas"], f"{name}: minReplicas <= maxReplicas")
        if dep:
            ok(all("cpu" in c.get("resources", {}).get("requests", {}) for c in dep["spec"]["template"]["spec"]["containers"]),
               f"{name}: 目标容器都写了 requests.cpu（否则 HPA 算不出使用率）")
            ok(spec["minReplicas"] <= dep["spec"].get("replicas", 1) <= spec["maxReplicas"],
               f"{name}: Deployment 初始副本数在 HPA 范围内")

    print("【5】PodDisruptionBudget")
    for name, pdb in by_kind.get("PodDisruptionBudget", {}).items():
        sel = pdb["spec"]["selector"]["matchLabels"]
        matched = [d for d in deployments.values() if sel.items() <= d["spec"]["template"]["metadata"]["labels"].items()]
        ok(len(matched) > 0, f"{name}: selector 匹配到了 Pod")
        if matched:
            ok(pdb["spec"].get("minAvailable", 0) < min(d["spec"].get("replicas", 1) for d in matched),
               f"{name}: minAvailable 小于副本数（否则节点维护时一个都赶不走，维护会卡住）")

    print("【6】Ingress")
    for name, ing in by_kind.get("Ingress", {}).items():
        for rule in ing["spec"]["rules"]:
            for path in rule["http"]["paths"]:
                backend = path["backend"]["service"]
                svc = services.get(backend["name"])
                ok(svc is not None, f"{name}: {rule['host']} 指向的 Service {backend['name']} 存在")
                if svc:
                    port = backend["port"].get("name", backend["port"].get("number"))
                    ok(port in {p.get("name") for p in svc["spec"]["ports"]} | {p["port"] for p in svc["spec"]["ports"]},
                       f"{name}: {rule['host']} 用的端口 {port} 在 Service 上存在")
    return problems


def self_test(docs: list[dict]) -> int:
    """故意改坏三处，确认检查脚本不是「永远说通过」。"""
    broken = copy.deepcopy(docs)
    for d in broken:
        if d["kind"] == "Service" and d["metadata"]["name"] == "product-java":
            d["spec"]["selector"] = {"app": "product"}          # 标签写错
        if d["kind"] == "Deployment" and d["metadata"]["name"] == "product-python":
            c = d["spec"]["template"]["spec"]["containers"][0]
            del c["resources"]["requests"]["cpu"]                # 忘了 requests.cpu
            c["image"] = "shop/product-python:latest"            # 用了 latest
    print("===== 自测：故意改坏 3 处 =====")
    problems = check(broken)
    print(f"\n自测发现 {len(problems)} 个问题（期望至少 3 个）")
    return 0 if len(problems) >= 3 else 1


def main() -> int:
    docs = load_docs(K8S_DIR)
    print(f"读取了 {len(docs)} 个资源：" + ", ".join(f"{d['kind']}/{d['metadata']['name']}" for d in docs) + "\n")
    if "--self-test" in sys.argv:
        return self_test(docs)
    problems = check(docs)
    print()
    if problems:
        print(f"发现 {len(problems)} 个问题")
        return 1
    print("全部通过")
    return 0


if __name__ == "__main__":
    sys.exit(main())
