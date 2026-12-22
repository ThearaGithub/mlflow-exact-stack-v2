#!/usr/bin/env python3
"""One-click logins for the local demo UIs.

Serves a small launchpad on port 8070 (modern profile, service `ui-login`).
The browser talks only to this page; this page logs in to Superset, Airflow
and MinIO with the demo accounts and hands the browser the session cookie.
Cookies on localhost are shared across ports, so the redirect lands logged in.

  /                       launchpad with links and credentials
  /login/superset         log in as the Superset admin, open the dashboard
  /login/airflow          log in as the Airflow admin, open /home
  /login/minio            log in to the MinIO console, open /browser
  /login/vault            seed Vault UI's browser token, open Vault at /ui/
  /ui/... , /v1/...       reverse proxy to Vault so its UI shares this origin

Vault's web UI keeps its token in browser storage (localStorage), which is per
origin. Serving the Vault UI through this same origin lets /login/vault seed
that storage and land logged in, without a copy/paste.

Stdlib only. Demo only: it holds the well-known demo credentials and must stay
on localhost, like the rest of this stack.
"""

from __future__ import annotations

import html
import http.client
import json
import os
import re
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PORT = int(os.environ.get("UI_LOGIN_PORT", "8070"))
SUPERSET_URL = os.environ.get("SUPERSET_URL", "http://superset:8088").rstrip("/")
AIRFLOW_URL = os.environ.get("AIRFLOW_URL", "http://airflow:8080").rstrip("/")
MINIO_URL = os.environ.get("MINIO_URL", "http://minio:9001").rstrip("/")
VAULT_URL = os.environ.get("VAULT_URL", "http://vault:8200").rstrip("/")
VAULT_TOKEN = os.environ.get("VAULT_TOKEN", "lakehouse-dev-root")
SUPERSET_USER = os.environ.get("SUPERSET_ADMIN_USER", "admin")
SUPERSET_PASSWORD = os.environ.get("SUPERSET_ADMIN_PASSWORD", "admin")
AIRFLOW_USER = os.environ.get("AIRFLOW_ADMIN_USER", "admin")
AIRFLOW_PASSWORD = os.environ.get("AIRFLOW_ADMIN_PASSWORD", "admin")
MINIO_USER = os.environ.get("MINIO_ROOT_USER", "minioadmin")
MINIO_PASSWORD = os.environ.get("MINIO_ROOT_PASSWORD", "minioadmin")


def request(url, method="GET", headers=None, body=None, timeout=20):
    parts = urllib.parse.urlsplit(url)
    conn_class = (
        http.client.HTTPSConnection if parts.scheme == "https" else http.client.HTTPConnection
    )
    conn = conn_class(parts.hostname, parts.port, timeout=timeout)
    path = parts.path or "/"
    if parts.query:
        path += "?" + parts.query
    conn.request(method, path, body=body, headers=headers or {})
    response = conn.getresponse()
    data = response.read()
    response_headers = response.getheaders()
    status = response.status
    conn.close()
    return status, response_headers, data


def header_values(headers, name):
    return [value for key, value in headers if key.lower() == name.lower()]


def cookies_from(headers):
    cookies = {}
    for raw in header_values(headers, "set-cookie"):
        pair = raw.split(";", 1)[0]
        if "=" in pair:
            key, value = pair.split("=", 1)
            cookies[key.strip()] = value.strip()
    return cookies


def form_login(app_url, username, password, login_path="/login/"):
    """Log in through a Flask login form (csrf_token + session cookie)."""
    status, headers, body = request(app_url + login_path)
    if status != 200:
        raise RuntimeError(f"{app_url}{login_path} answered HTTP {status}")
    page = body.decode("utf-8", "ignore")
    match = re.search(r'name="csrf_token"[^>]*value="([^"]+)"', page)
    if not match:
        match = re.search(r'value="([^"]+)"[^>]*name="csrf_token"', page)
    if not match:
        raise RuntimeError(f"no csrf_token on {app_url}{login_path}")
    csrf = match.group(1)

    jar = cookies_from(headers)
    data = urllib.parse.urlencode(
        {"username": username, "password": password, "csrf_token": csrf}
    ).encode()
    status, headers, _ = request(
        app_url + login_path,
        "POST",
        headers={
            "Content-Type": "application/x-www-form-urlencoded",
            "Referer": app_url + login_path,
            "Cookie": "; ".join(f"{k}={v}" for k, v in jar.items()),
        },
        body=data,
    )
    cookies = cookies_from(headers)
    session = cookies.get("session") or jar.get("session")
    if status not in (301, 302, 303) or not session:
        raise RuntimeError(f"login to {app_url} failed (HTTP {status})")
    return session


def minio_login():
    body = json.dumps({"accessKey": MINIO_USER, "secretKey": MINIO_PASSWORD}).encode()
    status, headers, _ = request(
        MINIO_URL + "/api/v1/login",
        "POST",
        headers={"Content-Type": "application/json"},
        body=body,
    )
    token = cookies_from(headers).get("token")
    if status != 204 or not token:
        raise RuntimeError(f"MinIO login failed (HTTP {status})")
    return token


def vault_cluster_name():
    """Ask Vault for the cluster name the UI uses to key its stored token."""
    status, _, data = request(VAULT_URL + "/v1/sys/seal-status")
    if status != 200:
        raise RuntimeError(f"Vault seal-status answered HTTP {status}")
    payload = json.loads(data.decode("utf-8"))
    name = payload.get("cluster_name")
    if not name:
        raise RuntimeError("Vault seal-status has no cluster_name")
    return name


def vault_auto_login_page(cluster):
    """HTML that stores the dev token where the Vault UI looks for it."""
    token_data = {
        "authMethodType": "token",
        "authMountPath": "token",
        "displayName": "root",
        # Deliberately not ["root"]: the production UI deletes root tokens from
        # localStorage on load. The real token is still sent as X-Vault-Token.
        "policies": [],
        "renewable": False,
        "token": VAULT_TOKEN,
        "ttl": None,
        "tokenExpirationEpoch": None,
        "userRootNamespace": "",
    }
    key = "vault-token\u2603" + cluster
    script = (
        "localStorage.setItem("
        + json.dumps(key)
        + ","
        + json.dumps(json.dumps(token_data))
        + ");"
        + "localStorage.setItem('selectedAuth','token');"
        + "window.location.replace('/ui/');"
    )
    return (
        '<!doctype html><html><head><meta charset="utf-8">'
        "<title>Opening Vault</title></head><body>"
        "<p>Signing in to Vault...</p>"
        "<script>" + script + "</script>"
        "</body></html>"
    )


PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Lakehouse launchpad</title>
<style>
  body {{ font-family: system-ui, sans-serif; margin: 2rem auto; max-width: 860px; color: #1c2733; }}
  h1 {{ font-size: 1.5rem; }}
  p.sub {{ color: #5a6b7c; margin-top: -0.6rem; }}
  .grid {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(240px, 1fr)); gap: 12px; }}
  .card {{ border: 1px solid #d9e1e8; border-radius: 8px; padding: 12px 14px; }}
  .card h2 {{ font-size: 1rem; margin: 0 0 4px; }}
  .card p {{ font-size: 0.85rem; color: #5a6b7c; margin: 0 0 10px; }}
  a.btn {{ display: inline-block; padding: 7px 12px; border-radius: 6px; background: #1f6feb;
           color: #fff; text-decoration: none; font-size: 0.9rem; }}
  a.btn.secondary {{ background: #eef3f8; color: #1c2733; border: 1px solid #cfdae5; }}
  code {{ background: #eef3f8; padding: 1px 5px; border-radius: 4px; }}
</style>
</head>
<body>
<h1>Lakehouse launchpad</h1>
<p class="sub">One click logs you in where the app allows it. Keep this page on localhost.</p>
<div class="grid">
  <div class="card">
    <h2>Superset</h2>
    <p>Dashboards. Opens <code>Churn Dashboard (Trino)</code>.</p>
    <a class="btn" href="/login/superset">Open dashboard</a>
    <a class="btn secondary" href="http://localhost:8088/" target="_blank" rel="noopener">Plain page</a>
  </div>
  <div class="card">
    <h2>Airflow</h2>
    <p>DAG <code>churn_marts</code>. Admin home.</p>
    <a class="btn" href="/login/airflow">Open Airflow</a>
  </div>
  <div class="card">
    <h2>MinIO</h2>
    <p>Object store: buckets <code>warehouse</code> and <code>mlflow</code>.</p>
    <a class="btn" href="/login/minio">Open MinIO</a>
  </div>
  <div class="card">
    <h2>Vault</h2>
    <p>Dev mode. Opens already signed in. Token: <code>{vault_token}</code></p>
    <a class="btn" href="/login/vault" target="_blank" rel="noopener">Open Vault</a>
    <a class="btn secondary" href="http://localhost:8200/ui/" target="_blank" rel="noopener">Plain UI</a>
    <button class="btn secondary" type="button" onclick="navigator.clipboard.writeText('{vault_token}')">Copy token</button>
  </div>
  <div class="card">
    <h2>Streamlit</h2>
    <p>Ad-hoc questions on the lakehouse table. No login.</p>
    <a class="btn" href="http://localhost:8501/" target="_blank" rel="noopener">Open Streamlit</a>
  </div>
  <div class="card">
    <h2>MLflow</h2>
    <p>Experiments, runs, models. No login.</p>
    <a class="btn" href="http://localhost:5000/" target="_blank" rel="noopener">Open MLflow</a>
  </div>
  <div class="card">
    <h2>JupyterLab</h2>
    <p>Notebook <code>notebooks/lakehouse_mlflow.ipynb</code>. No login.</p>
    <a class="btn" href="http://localhost:8888/" target="_blank" rel="noopener">Open JupyterLab</a>
  </div>
  <div class="card">
    <h2>Nessie</h2>
    <p>Catalog: current <code>main</code> commit.</p>
    <a class="btn" href="http://localhost:19120/api/v2/trees/main" target="_blank" rel="noopener">Open Nessie</a>
  </div>
</div>
</body>
</html>
"""


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        return

    def send_html(self, text, status=200):
        data = text.encode()
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def redirect_with_cookie(self, location, name, value):
        self.send_response(302)
        self.send_header("Location", location)
        self.send_header(
            "Set-Cookie", f"{name}={value}; Path=/; HttpOnly; SameSite=Lax; Max-Age=43200"
        )
        self.send_header("Content-Length", "0")
        self.end_headers()

    def proxy_to_vault(self, method):
        """Forward /ui and /v1 requests to Vault, keeping the launchpad origin."""
        parts = urllib.parse.urlsplit(VAULT_URL)
        body = None
        length = int(self.headers.get("Content-Length") or 0)
        if length:
            body = self.rfile.read(length)
        headers = {}
        for key, value in self.headers.items():
            lower = key.lower()
            if lower in ("host", "connection", "content-length", "accept-encoding"):
                continue
            headers[key] = value
        # Vault's embedded UI only sends the HTML body when gzip is accepted.
        headers["Accept-Encoding"] = "gzip"
        headers["Host"] = parts.netloc
        conn = http.client.HTTPConnection(parts.hostname, parts.port, timeout=30)
        try:
            conn.request(method, self.path, body=body, headers=headers)
            response = conn.getresponse()
            data = response.read()
            self.send_response(response.status)
            for key, value in response.getheaders():
                lower = key.lower()
                if lower in ("connection", "transfer-encoding", "content-length", "keep-alive"):
                    continue
                if lower == "location":
                    for prefix in (VAULT_URL, "http://localhost:8200", "http://127.0.0.1:8200"):
                        if value.startswith(prefix):
                            value = value[len(prefix):] or "/"
                self.send_header(key, value)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            if method != "HEAD":
                self.wfile.write(data)
        finally:
            conn.close()

    def handle_vault_proxy(self, method):
        path = self.path.split("?", 1)[0]
        if path == "/ui" or path.startswith("/ui/") or path == "/v1" or path.startswith("/v1/"):
            try:
                return self.proxy_to_vault(method)
            except Exception as error:
                message = html.escape(str(error))
                return self.send_html(
                    f"<h1>Vault proxy failed</h1><p>{message}</p>", 502
                )
        return False

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        if self.handle_vault_proxy("GET") is not False:
            return
        try:
            if path == "/healthz":
                return self.send_html("ok")
            if path == "/":
                return self.send_html(PAGE.format(vault_token=html.escape(VAULT_TOKEN)))
            if path == "/login/superset":
                session = form_login(SUPERSET_URL, SUPERSET_USER, SUPERSET_PASSWORD)
                return self.redirect_with_cookie(
                    "http://localhost:8088/superset/dashboard/1/", "session", session
                )
            if path == "/login/airflow":
                session = form_login(AIRFLOW_URL, AIRFLOW_USER, AIRFLOW_PASSWORD)
                return self.redirect_with_cookie("http://localhost:8085/home", "session", session)
            if path == "/login/minio":
                token = minio_login()
                return self.redirect_with_cookie("http://localhost:9001/browser", "token", token)
            if path == "/login/vault":
                return self.send_html(vault_auto_login_page(vault_cluster_name()))
        except Exception as error:
            message = html.escape(str(error))
            return self.send_html(
                f"<h1>Login failed</h1><p>{message}</p>"
                "<p>Is the stack up? Check <code>docker compose --profile modern ps</code>. "
                '<a href="/">Back to launchpad</a></p>',
                500,
            )
        self.send_html("<h1>Not found</h1>", 404)

    def do_HEAD(self):
        if self.handle_vault_proxy("HEAD") is not False:
            return
        self.send_response(404)
        self.end_headers()

    def do_POST(self):
        if self.handle_vault_proxy("POST") is not False:
            return
        self.send_response(405)
        self.end_headers()

    def do_PUT(self):
        if self.handle_vault_proxy("PUT") is not False:
            return
        self.send_response(405)
        self.end_headers()

    def do_PATCH(self):
        if self.handle_vault_proxy("PATCH") is not False:
            return
        self.send_response(405)
        self.end_headers()

    def do_DELETE(self):
        if self.handle_vault_proxy("DELETE") is not False:
            return
        self.send_response(405)
        self.end_headers()

    def do_LIST(self):
        if self.handle_vault_proxy("LIST") is not False:
            return
        self.send_response(405)
        self.end_headers()


def main():
    server = ThreadingHTTPServer(("0.0.0.0", PORT), Handler)
    print(f"ui-login launchpad on http://localhost:{PORT}/", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
