# Avizor - proxy (Render gratis) -> Worker de licencias (Cloudflare)
# El secreto compartido con el Worker se lee de la variable de entorno PROXY_SECRET
# (se configura en Render > Environment; nunca va en el repo).
# El Worker solo fia la IP real del cliente (X-Forwarded-For) si el secreto coincide.
import os

from flask import Flask, Response, request
import requests

UPSTREAM = os.environ.get("UPSTREAM", "https://avizor-licencias.avizor-licencias.workers.dev")
PROXY_SECRET = os.environ.get("PROXY_SECRET", "")

app = Flask(__name__)
METHODS = ["GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"]


def _forward(path):
    qs = request.query_string.decode("utf-8", "replace")
    url = UPSTREAM + "/" + path + ("?" + qs if qs else "")
    headers = {}
    for h in ("Content-Type", "X-Admin-Token", "Authorization", "Accept"):
        if h in request.headers:
            headers[h] = request.headers[h]
    xff = request.headers.get("X-Forwarded-For", "")
    if xff:
        headers["X-Forwarded-For"] = xff
    elif request.remote_addr:
        headers["X-Forwarded-For"] = request.remote_addr
    if PROXY_SECRET:
        headers["X-Proxy-Secret"] = PROXY_SECRET
    headers["X-Proxy-Name"] = "render-proxy"
    data = request.get_data() if request.content_length else None
    try:
        r = requests.request(request.method, url, headers=headers, data=data, timeout=25)
    except Exception:
        return Response('{"error":"proxy_upstream_error"}', status=502,
                        content_type="application/json")
    resp_headers = {}
    for h in ("Content-Type", "Cache-Control", "Access-Control-Allow-Origin",
              "Access-Control-Allow-Headers", "Access-Control-Allow-Methods"):
        if h in r.headers:
            resp_headers[h] = r.headers[h]
    return Response(r.content, status=r.status_code, headers=resp_headers)


@app.route("/", defaults={"path": ""}, methods=METHODS)
@app.route("/<path:path>", methods=METHODS)
def proxy(path):
    return _forward(path)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", "8000")))
