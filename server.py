import os
from fastapi import FastAPI, Request
import requests
from sap_client_cf import SapClientCF

app = FastAPI()

SAP_BASE_URL = os.getenv("SAP_API_BASE_URL", "")
SAP_USER = os.getenv("SAP_USERNAME", "")
SAP_PASS = os.getenv("SAP_PASSWORD", "")

@app.get("/")
async def root():
    return {"message": "MCP Server is running"}

# Local (VPN) endpoint — use only when running locally
@app.post("/api/create-salesorder")
async def create_sales_order_local(request: Request):
    try:
        body = await request.json()
        service_root = f"{SAP_BASE_URL}API_SALES_ORDER_SRV/"
        entity_path = f"{service_root}A_SalesOrder"

        session = requests.Session()
        headers_fetch = {
            "x-csrf-token": "Fetch",
            "Accept": "application/json",
            "X-Requested-With": "XMLHttpRequest",
            "sap-client": "100"
        }
        token_resp = session.get(service_root, auth=(SAP_USER, SAP_PASS), headers=headers_fetch, timeout=30)
        token = token_resp.headers.get("x-csrf-token")
        cookies = token_resp.cookies.get_dict()

        if not token:
            return {"status": "failed", "message": "CSRF token not received"}

        headers_post = {
            "x-csrf-token": token,
            "Accept": "application/json",
            "Content-Type": "application/json",
            "sap-client": "100"
        }
        resp = session.post(entity_path, json=body, auth=(SAP_USER, SAP_PASS),
                            headers=headers_post, cookies=cookies, timeout=60)

        return {"status": resp.status_code, "response": resp.text}

    except Exception as e:
        return {"status": "error", "message": str(e)}

# Cloud Foundry endpoint — Option A (uses Destination + Connectivity)
@app.post("/api/cf/create-salesorder")
async def create_sales_order_cf(request: Request):
    try:
        payload = await request.json()
        client = SapClientCF(destination_name=os.getenv("DESTINATION_NAME", "E8D"))
        result = client.create_sales_order(payload)
        return result
    except Exception as e:
        print("CF ERROR:", e)
        return {"status": "error", "message": str(e)}

if __name__ == "__main__":
    import uvicorn
    print("CF PORT:", os.environ.get("PORT"))
    uvicorn.run("server:app", host="0.0.0.0", port=int(os.environ.get("PORT", 8080)), reload=False)
