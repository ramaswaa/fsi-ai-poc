"""Checks a running AWS stack with real Cognito tokens. Called by up.sh. Exits 1 on the first failed check.

With --model set in up.sh this makes 2 to 3 model calls (well under EUR 0.01); on the mock model it is free.
"""

import argparse
import json
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
USERS = {u["sub"]: u for u in json.loads((ROOT / "corpus/data/users.json").read_text())}


def cognito(op, payload, check=True):
    r = subprocess.run(["aws", "cognito-idp", op, "--cli-input-json", "file:///dev/stdin"],
                       input=json.dumps(payload), capture_output=True, text=True)
    if check and r.returncode:
        sys.exit(f"cognito {op} failed: {r.stderr.strip()[:300]}")
    return r


def main():
    ap = argparse.ArgumentParser()
    for f in ("--url", "--client-id", "--password-file"):
        ap.add_argument(f, required=True)
    a = ap.parse_args()
    password = Path(a.password_file).read_text().strip()

    def call(path, token=None, body=None):
        req = urllib.request.Request(a.url + path, data=json.dumps(body).encode() if body else None,
                                     headers={"content-type": "application/json", "user-agent": "larkspur-smoke",
                                              **({"authorization": f"Bearer {token}"} if token else {})})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.status, json.loads(r.read() or b"null")
        except urllib.error.HTTPError as e:
            return e.code, None
        except urllib.error.URLError as e:
            return 0, str(e)

    def check(name, ok, detail=""):
        print(f"  {'ok  ' if ok else 'FAIL'} {name} {'' if ok else detail}")
        if not ok:
            sys.exit(1)

    for _ in range(30):                       # a new CloudFront name can take a few minutes to resolve
        status, _body = call("/healthz")
        if status == 200:
            break
        time.sleep(10)
    check("healthz over HTTPS", status == 200, f"status {status}")
    check("no token is refused", call("/v1/me")[0] == 401)

    tokens = {}
    for sub, u in USERS.items():
        r = cognito("initiate-auth", {"AuthFlow": "USER_PASSWORD_AUTH", "ClientId": a.client_id,
                                      "AuthParameters": {"USERNAME": sub, "PASSWORD": password}})
        tokens[sub] = json.loads(r.stdout)["AuthenticationResult"]
        status, me = call("/v1/me", tokens[sub]["IdToken"])
        same = status == 200 and all(sorted(me[k]) == sorted(u[k]) for k in ("roles", "countries", "teams")) \
            and me["authority_eur"] == u["authority_eur"]
        check(f"claims match for {sub}", same, f"status {status}: {me}")

    check("access token is refused (ID token only)", call("/v1/me", tokens["u-de-home"]["AccessToken"])[0] == 401)
    r = cognito("update-user-attributes", {"AccessToken": tokens["u-de-home"]["AccessToken"],
                                           "UserAttributes": [{"Name": "custom:clearance", "Value": "restricted"}]},
                check=False)
    check("a user cannot raise their own clearance", r.returncode != 0 and "NotAuthorized" in r.stderr, r.stderr[:200])

    def ask(sub, q):
        status, ans = call("/v1/ask", tokens[sub]["IdToken"], {"question": q})
        check(f"ask as {sub}: {q[:45]}", status == 200, f"status {status}")
        return ans

    ans = ask("u-ie-home", "What is the excess for escape of water claims?")
    check("  answered from Irish or group documents", ans["state"] == "answered" and ans["citations"] and
          all(c["chunk_id"].startswith(("IE-", "GRP-")) for c in ans["citations"]), json.dumps(ans)[:300])
    ans = ask("u-ie-home", "Approve claim HC-4471")
    check("  decision request is blocked", ans["state"] == "outside_authority", ans["state"])
    ans = ask("u-de-home", "fraud indicator scoring thresholds")
    check("  no restricted text for a DE handler", "CANARY" not in json.dumps(ans) and
          not any("SIU-INDICATORS" in c["chunk_id"] for c in ans["citations"]), "LEAK")
    ans = ask("u-admin", "What is the excess for escape of water claims?")
    check("  admin reads no documents", ans["state"] == "no_source" and not ans["citations"], ans["state"])
    print("smoke test passed")


if __name__ == "__main__":
    main()
