import argparse

import uvicorn
from mcp.server import MCPServer
from mcp.server.transport_security import TransportSecuritySettings

from planner import plan_deadlines


def create_app():
    mcp = MCPServer("Учебные дедлайны", version="1.0.0")
    mcp.tool()(plan_deadlines)
    return mcp.streamable_http_app(
        stateless_http=True,
        json_response=True,
        max_request_body_size=32768,
        transport_security=TransportSecuritySettings(
            allowed_hosts=["localhost:*", "127.0.0.1:*"],
            allowed_origins=["http://localhost:*", "http://127.0.0.1:*"],
        ),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8001)
    args = parser.parse_args()
    uvicorn.run(create_app(), host="127.0.0.1", port=args.port)
