import json
from pathlib import Path
import subprocess

root = Path(__file__).resolve().parents[1]
dashboard = json.loads((root / "platform/grafana/dashboards/infrastructure.json").read_text())
panels = {panel["id"]: panel for panel in dashboard["panels"]}
series = []


def add(metric, values, **labels):
    for machine in ("vm01", "vm02"):
        dimensions = dict(job="node", machine=machine, **labels)
        selector = ",".join(f'{key}="{value}"' for key, value in dimensions.items())
        series.append({"series": f"{metric}{{{selector}}}", "values": values})


for cpu, idle, user in [("0", 12, 3), ("1", 6, 9)]:
    add("node_cpu_seconds_total", f"0+{idle}x8", mode="idle", cpu=cpu)
    add("node_cpu_seconds_total", f"0+{user}x8", mode="user", cpu=cpu)
add("node_memory_MemTotal_bytes", "1000+0x8")
add("node_memory_MemAvailable_bytes", "400+0x8")
for field, value in [("size", 1000), ("free", 400), ("avail", 200)]:
    add(f"node_filesystem_{field}_bytes", f"{value}+0x8", mountpoint="/", fstype="ext4", device="/dev/root")
for device in ("nvme0n1", "sda", "nvme0n1p1", "loop0"):
    for field, increment in [("reads_completed_total", 60), ("writes_completed_total", 30),
                             ("read_bytes_total", 1500), ("written_bytes_total", 3000)]:
        add(f"node_disk_{field}", f"0+{increment}x8", device=device)
for device in ("eth0", "docker0"):
    add("node_network_receive_bytes_total", "0+1500x8", device=device)
    add("node_network_transmit_bytes_total", "0+3000x8", device=device)

cases = []
for panel_id, value in [(21, 40), (22, 60), (23, 12), (24, 75), (25, 600), (26, 300)]:
    expression = panels[panel_id]["targets"][0]["expr"].replace("$__rate_interval", "1m")
    cases.append({
        "expr": f"sum by(machine) ({expression})",
        "eval_time": "2m",
        "exp_samples": [{"labels": f'{{machine="{machine}"}}', "value": value} for machine in ("vm01", "vm02")],
    })
suite = {"fuzzy_compare": True, "tests": [{"interval": "15s", "input_series": series, "promql_expr_test": cases}]}
images = subprocess.check_output(["docker", "compose", "-f", str(root / "platform/compose.yaml"), "config", "--images"], text=True)
image = next(line for line in images.splitlines() if line.startswith("prom/prometheus@") or line.startswith("prom/prometheus:"))
subprocess.run(["docker", "run", "--rm", "-i", "--network", "none", "--entrypoint", "/bin/promtool",
                image, "test", "rules", "/dev/stdin"], input=json.dumps(suite), text=True, check=True)
