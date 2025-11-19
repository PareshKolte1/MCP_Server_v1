import os
import json
import requests

class SapClientCF:
    def __init__(self, destination_name="E8D"):
        self.destination_name = destination_name
        vcap = json.loads(os.getenv("VCAP_SERVICES", "{}"))
        if "destination" not in vcap:
            raise Exception("Destination service not bound to this app")
        if "connectivity" not in vcap:
            raise Exception("Connectivity service not bound to this app")
        self.dest_credentials = vcap["destination"][0]["credentials"]
        self.conn_credentials = vcap["connectivity"][0]["credentials"]

    def _get_destination_token(self):
        creds = self.dest_credentials
        print("🔍 DEST CREDS KEYS:", list(creds.keys()))
        auth_url = creds.get("url")
        if not auth_url:
            raise RuntimeError("'url' missing in destination credentials")
        token_url = auth_url.rstrip("/") + "/oauth/token"
        clientid = creds.get("clientid")
        clientsecret = creds.get("clientsecret")
        resp = requests.post(token_url, data={"grant_type": "client_credentials"},
                             auth=(clientid, clientsecret), timeout=30)
        resp.raise_for_status()
        return resp.json().get("access_token")

    def _get_destination_config(self, dest_token):
        dest_cfg_url = f"{self.dest_credentials['uri']}/destination-configuration/v1/destinations/{self.destination_name}"
        resp = requests.get(dest_cfg_url, headers={"Authorization": f"Bearer {dest_token}"}, timeout=30)
        resp.raise_for_status()
        return resp.json()

    def _get_connectivity_token(self):
        creds = self.conn_credentials
        print("🔍 CONNECTIVITY CREDS KEYS:", list(creds.keys()))
        token_url = creds.get("token_service_url")
        if not token_url:
            raise RuntimeError("Connectivity token_service_url missing")
        if not token_url.startswith("http"):
            token_url = "https://" + token_url
        if not token_url.endswith("/oauth/token"):
            token_url = token_url.rstrip("/") + "/oauth/token"
        print("➡️ CONNECTIVITY TOKEN URL:", token_url)
        clientid = creds.get("clientid")
        clientsecret = creds.get("clientsecret")
        resp = requests.post(token_url, data={"grant_type": "client_credentials"},
                             auth=(clientid, clientsecret), timeout=30)
        if "json" not in resp.headers.get("content-type", ""):
            print("❌ CONNECTIVITY TOKEN RAW:", resp.text)
            raise RuntimeError("Connectivity token endpoint did not return JSON")
        resp.raise_for_status()
        return resp.json().get("access_token")

    def create_sales_order(self, payload):
        try:
            print("🔍 Step 1: Getting Destination Token")
            dest_token = self._get_destination_token()
            print("🔍 Step 2: Fetch Destination Config")
            dest_cfg = self._get_destination_config(dest_token)
            system_url = dest_cfg["destinationConfiguration"]["URL"].rstrip("/")
            final_post_url = f"{system_url}/sap/opu/odata/sap/API_SALES_ORDER_SRV/A_SalesOrder"
            print("➡️ FINAL CALL URL:", final_post_url)
            print("🔍 Step 3: Getting Connectivity Token")
            conn_token = self._get_connectivity_token()
            proxy_host = self.conn_credentials["onpremise_proxy_host"]
            proxy_port = self.conn_credentials.get("onpremise_proxy_http_port") or self.conn_credentials.get("onpremise_proxy_port")
            proxies = {"http": f"http://{proxy_host}:{proxy_port}", "https": f"http://{proxy_host}:{proxy_port}"}
            headers_fetch = {
    		"x-csrf-token": "Fetch",
    		"sap-client": dest_cfg["destinationConfiguration"].get("sap-client", "100"),
    		"Proxy-Authorization": f"Bearer {conn_token}"
		}


            print("🔍 Step 4: Fetching CSRF token")
            csrf_resp = requests.get(final_post_url, headers=headers_fetch, proxies=proxies, verify=False, timeout=30)
            csrf_token = csrf_resp.headers.get("x-csrf-token")
            if not csrf_token:
                print("❌ No CSRF token. Status:", csrf_resp.status_code)
                print("❌ Body:", csrf_resp.text)
                return {"error": "CSRF token missing", "details": csrf_resp.text}
            headers_post = {
                "x-csrf-token": csrf_token,
                "Content-Type": "application/json",
                "Accept": "application/json",
                "Authorization": f"Bearer {conn_token}",
                "sap-client": dest_cfg["destinationConfiguration"].get("sap-client", "100")
            }
            cookies = csrf_resp.cookies.get_dict()
            print("🔍 Step 5: Posting Sales Order")
            post_resp = requests.post(final_post_url, json=payload, headers=headers_post, cookies=cookies, proxies=proxies, verify=False, timeout=60)
            print("🔍 SAP Code:", post_resp.status_code)
            print("🔍 SAP Body:", post_resp.text)
            return {"status": post_resp.status_code, "response": post_resp.text}
        except Exception as e:
            print("CF ERROR:", str(e))
            return {"error": str(e)}
