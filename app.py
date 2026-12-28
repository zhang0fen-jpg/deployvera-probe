import json, os, platform, shutil, socket, time, urllib.request, uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from datetime import datetime, timezone

START = time.time()
BOOT_ID = uuid.uuid4().hex[:12]
STATE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "probe-state.json")
TARGETS = ["https://bonus.us.ci/", "https://exampass.jp/", "https://digitallink.de5.net/"]

def now():
    return datetime.now(timezone.utc).isoformat()

def meminfo():
    out = {}
    try:
        for line in open("/proc/meminfo"):
            k, v = line.split(":", 1)
            if k in ("MemTotal", "MemAvailable"):
                out[k] = v.strip()
    except Exception as e:
        out["error"] = str(e)
    return out

def outbound_ip():
    try:
        with urllib.request.urlopen("https://api.ipify.org?format=json", timeout=5) as r:
            return json.loads(r.read().decode())
    except Exception as e:
        return {"error": str(e)}

def read_state():
    try:
        return json.load(open(STATE))
    except Exception:
        return None

class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass
    def send_json(self, obj, code=200):
        body = json.dumps(obj, ensure_ascii=False, indent=2).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
    def do_GET(self):
        if self.path == "/ping":
            return self.send_json({"ok": True, "time_utc": now(), "boot_id": BOOT_ID})
        if self.path == "/persist":
            prev = read_state()
            state = {
                "counter": (prev or {}).get("counter", 0) + 1,
                "first_written_utc": (prev or {}).get("first_written_utc", now()),
                "last_written_utc": now(),
                "last_boot_id": BOOT_ID,
                "marker": "deployvera-probe-persistence-test",
            }
            os.makedirs(os.path.dirname(STATE), exist_ok=True)
            with open(STATE, "w") as f:
                json.dump(state, f, indent=2)
            return self.send_json({"previous": prev, "current": state, "state_file": STATE})
        if self.path == "/targets":
            results = []
            for url in TARGETS:
                t0 = time.time()
                try:
                    req = urllib.request.Request(url, headers={"User-Agent": "deployvera-probe/1.0"})
                    with urllib.request.urlopen(req, timeout=10) as r:
                        r.read(2048)
                        results.append({"url": url, "status": r.status, "ms": round((time.time()-t0)*1000)})
                except Exception as e:
                    results.append({"url": url, "error": str(e), "ms": round((time.time()-t0)*1000)})
            return self.send_json({"from_boot_id": BOOT_ID, "time_utc": now(), "results": results})
        if self.path in ("/", "/info"):
            disk = shutil.disk_usage("/")
            return self.send_json({
                "service": "deployvera-probe",
                "time_utc": now(),
                "boot_id": BOOT_ID,
                "uptime_sec": round(time.time() - START),
                "hostname": socket.gethostname(),
                "platform": platform.platform(),
                "machine": platform.machine(),
                "python": platform.python_version(),
                "cpu_count": os.cpu_count(),
                "loadavg": os.getloadavg() if hasattr(os, "getloadavg") else None,
                "meminfo": meminfo(),
                "disk_total_gb": round(disk.total / 1e9, 2),
                "disk_free_gb": round(disk.free / 1e9, 2),
                "outbound_ip": outbound_ip(),
                "persist_state": read_state(),
                "endpoints": ["/ping", "/persist", "/targets", "/info"],
            })
        return self.send_json({"error": "not found"}, 404)

if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8080"))
    print(f"deployvera-probe boot={BOOT_ID} listening 0.0.0.0:{port}", flush=True)
    ThreadingHTTPServer(("0.0.0.0", port), H).serve_forever()
