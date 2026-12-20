import argparse
from pathlib import Path

import uvicorn
from mcp.server import MCPServer
from mcp.server.transport_security import TransportSecuritySettings

from doctor import audit, load_peers


def create_app(config: Path):
    peers = load_peers(config)
    mcp = MCPServer("MCP Doctor", version="1.0.0")

    @mcp.tool()
    async def audit_mcp(reference: str, candidates: list[str], check_behavior: bool = False) -> dict:
        """Проверить MCP-серверы по настроенным псевдонимам и найти резерв с совпадающими схемами.

        reference — псевдоним основного сервера, candidates — список резервных.
        Проверяет initialize и tools/list, сравнивает входные и выходные схемы,
        выявляет отсутствующие инструменты и изменения аргументов. Если пользователь
        просит проверить результаты, передайте check_behavior=true: тогда выполняются
        только контрольные вызовы, заранее заданные владельцем конфигурации, на эталоне
        и узлах с совпадающими схемами. Совпадение схем само по себе не подтверждает поведение.
        """
        return await audit(peers, reference, candidates, check_behavior)

    return mcp.streamable_http_app(
        stateless_http=True,
        json_response=True,
        transport_security=TransportSecuritySettings(
            allowed_hosts=["localhost:*", "127.0.0.1:*"],
            allowed_origins=["http://localhost:*", "http://127.0.0.1:*"],
        ),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", type=Path, default=Path(__file__).with_name("peers.example.json"))
    parser.add_argument("--port", type=int, default=8002)
    args = parser.parse_args()
    uvicorn.run(create_app(args.config), host="127.0.0.1", port=args.port)
