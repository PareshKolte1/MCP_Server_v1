"""
MCP Unified Entry – Extends server.py with /v1/tools features
"""

from fastapi import FastAPI, Request, HTTPException
from pydantic import BaseModel
import requests
import server  # import existing SAP endpoints

app = server.app  # reuse FastAPI instance from server.py

# -------------------------------------------------------------
# MCP Tool Registration & Invocation Layer
# -------------------------------------------------------------
tools = {}

class Tool(BaseModel):
    name: str
    description: str
    type: str
    parameters: dict
    endpoints: list

@app.post("/v1/tools")
def register_tool(tool: Tool):
    tools[tool.name] = tool.dict()
    return {"message": "Tool registered successfully", "tool_name": tool.name}

@app.get("/v1/tools")
def list_tools():
    return {"registered_tools": list(tools.keys())}

@app.post("/v1/tools/invoke/{tool_name}")
async def invoke_tool(tool_name: str, request: Request):
    if tool_name not in tools:
        raise HTTPException(status_code=404, detail="Tool not found")

    tool = tools[tool_name]
    params = tool["parameters"]
    endpoint = tool["endpoints"][0]
    url = params["base_url"] + endpoint["path"]

    auth = None
    if params.get("auth_type") == "basic":
        auth = (params.get("username"), params.get("password"))

    resp = requests.request(
        method=endpoint["method"],
        url=url,
        params=endpoint.get("query"),
        auth=auth,
        headers={"Accept": "application/json"}
    )
    return {"status_code": resp.status_code, "response": resp.text}