import http.client
from pathlib import Path
import ssl
import subprocess
import tempfile
import time
import unittest


class GatewayRateLimitTest(unittest.TestCase):
    def test_limit_is_shared_across_routes(self):
        root = Path(__file__).resolve().parents[1]
        image = next(
            line.split("image:", 1)[1].strip()
            for line in (root / "gateway/compose.yaml").read_text().splitlines()
            if line.strip().startswith("image:")
        )
        with tempfile.TemporaryDirectory() as directory:
            files = Path(directory)
            subprocess.run(
                ["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes",
                 "-keyout", "key", "-out", "cert", "-subj", "/CN=localhost", "-days", "1"],
                cwd=files, check=True, stderr=subprocess.DEVNULL,
            )
            (files / "gateway.pem").write_bytes((files / "cert").read_bytes() + (files / "key").read_bytes())
            config = (root / "gateway/haproxy.cfg").read_text().partition("\nbackend application\n")[0]
            config = config.replace("/tls/gateway.pem", "/tmp/gateway.pem")
            (files / "gateway.cfg").write_text(config + "\nbackend application\n    http-request return status 200\n")
            container = subprocess.check_output(
                ["docker", "create", "-p", "127.0.0.1::8443", image, "haproxy", "-f", "/tmp/gateway.cfg"],
                text=True,
            ).strip()
            self.addCleanup(subprocess.run, ["docker", "rm", "-f", container], stdout=subprocess.DEVNULL)
            for name in ["gateway.pem", "gateway.cfg"]:
                subprocess.run(["docker", "cp", str(files / name), f"{container}:/tmp/{name}"], check=True)
            subprocess.run(["docker", "start", container], check=True, stdout=subprocess.DEVNULL)
            port = int(subprocess.check_output(["docker", "port", container, "8443/tcp"], text=True).rsplit(":", 1)[1])
            context = ssl.create_default_context(cafile=str(files / "cert"))
            client = http.client.HTTPSConnection("localhost", port, context=context, timeout=3)
            self.addCleanup(client.close)
            for attempt in range(30):
                try:
                    client.connect()
                    break
                except OSError:
                    if attempt == 29:
                        raise
                    time.sleep(0.1)
            for number in range(301):
                route = ["/api/learning", "/api/compliance", "/healthz"][number % 3]
                client.request("GET", route)
                response = client.getresponse()
                response.read()
                self.assertEqual(response.status, 200 if number < 300 else 429)
            self.assertEqual(response.getheader("Retry-After"), "10")


if __name__ == "__main__":
    unittest.main()
