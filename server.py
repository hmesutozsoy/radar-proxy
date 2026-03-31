from http.server import HTTPServer, BaseHTTPRequestHandler
import json
import urllib.request
import urllib.parse
import os

ICISLERI_BASE = "https://icisleri.gov.tr/ISAYWebPart/PolGenControlPointV2"

class ProxyHandler(BaseHTTPRequestHandler):
    def do_OPTIONS(self):
        """Handle CORS preflight"""
        self.send_response(200)
        self.send_cors_headers()
        self.end_headers()

    def do_GET(self):
        """Handle GetCities and GetDistricts"""
        path = self.path

        if path == "/api/cities":
            self.proxy_get(f"{ICISLERI_BASE}/GetCities")
        elif path.startswith("/api/districts"):
            params = urllib.parse.parse_qs(urllib.parse.urlparse(path).query)
            city_id = params.get("cityId", [""])[0]
            if city_id:
                self.proxy_get(f"{ICISLERI_BASE}/GetDistricts?cityId={city_id}")
            else:
                self.send_json(400, {"error": "cityId required"})
        elif path == "/api/health":
            self.send_json(200, {"status": "ok", "source": "icisleri.gov.tr"})
        else:
            self.send_json(404, {"error": "not found"})

    def do_POST(self):
        """Handle CreateRoute"""
        if self.path == "/api/route":
            try:
                content_length = int(self.headers.get('Content-Length', 0))
                body = self.rfile.read(content_length)
                data = json.loads(body)

                # Forward to İçişleri API
                form_data = urllib.parse.urlencode({
                    "fromLatitude": data.get("fromLatitude", ""),
                    "fromLongitude": data.get("fromLongitude", ""),
                    "toLatitude": data.get("toLatitude", ""),
                    "toLongitude": data.get("toLongitude", ""),
                    "fromDistrictId": data.get("fromDistrictId", ""),
                    "toDistrictId": data.get("toDistrictId", "")
                }).encode()

                req = urllib.request.Request(
                    f"{ICISLERI_BASE}/CreateRoute",
                    data=form_data,
                    headers={
                        "Content-Type": "application/x-www-form-urlencoded",
                        "User-Agent": "Mozilla/5.0",
                        "Referer": "https://www.icisleri.gov.tr/iller-arasi-radar-ve-kontrol-noktasi-uygulama-sayilari",
                        "Origin": "https://www.icisleri.gov.tr"
                    }
                )

                with urllib.request.urlopen(req, timeout=30) as resp:
                    result = resp.read().decode('utf-8')
                    self.send_response(200)
                    self.send_cors_headers()
                    self.send_header("Content-Type", "application/json; charset=utf-8")
                    self.end_headers()
                    self.wfile.write(result.encode('utf-8'))

            except urllib.error.HTTPError as e:
                self.send_json(502, {"error": f"İçişleri API error: {e.code}"})
            except Exception as e:
                self.send_json(500, {"error": str(e)})
        else:
            self.send_json(404, {"error": "not found"})

    def proxy_get(self, url):
        """Forward a GET request to İçişleri"""
        try:
            req = urllib.request.Request(url, headers={
                "User-Agent": "Mozilla/5.0",
                "Referer": "https://www.icisleri.gov.tr/",
            })
            with urllib.request.urlopen(req, timeout=15) as resp:
                result = resp.read().decode('utf-8')
                self.send_response(200)
                self.send_cors_headers()
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.end_headers()
                self.wfile.write(result.encode('utf-8'))
        except Exception as e:
            self.send_json(502, {"error": str(e)})

    def send_json(self, code, obj):
        self.send_response(code)
        self.send_cors_headers()
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps(obj).encode())

    def send_cors_headers(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")

    def log_message(self, format, *args):
        print(f"[{self.log_date_time_string()}] {format % args}")

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 10000))
    server = HTTPServer(("0.0.0.0", port), ProxyHandler)
    print(f"Radar proxy running on port {port}")
    print(f"Proxying to: {ICISLERI_BASE}")
    server.serve_forever()
