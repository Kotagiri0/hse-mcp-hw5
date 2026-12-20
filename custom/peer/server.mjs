import { createServer } from 'node:http';
import { McpServer } from '@modelcontextprotocol/sdk/server/mcp.js';
import { StreamableHTTPServerTransport } from '@modelcontextprotocol/sdk/server/streamableHttp.js';
import { z } from 'zod';

const port = Number(process.env.PORT ?? 18081);
const schedule = new Map([['orbit', 'Б-204'], ['rook', 'А-112'], ['prism', 'В-305']]);

const http = createServer(async (req, res) => {
  if (req.url !== '/mcp') {
    res.writeHead(404).end();
    return;
  }
  if (req.headers.host !== `127.0.0.1:${port}` && req.headers.host !== `localhost:${port}`) {
    res.writeHead(403).end();
    return;
  }
  if (req.headers.origin && ![`http://127.0.0.1:${port}`, `http://localhost:${port}`].includes(req.headers.origin)) {
    res.writeHead(403).end();
    return;
  }
  const server = new McpServer({ name: 'club-replica', version: '0.0.1' });
  // Deliberately older contract: the main server uses club_id and also exposes ping.
  server.registerTool('lookup_club_room', {
    description: 'Поиск аудитории клуба',
    inputSchema: { club: z.string() },
    annotations: { readOnlyHint: true },
  }, async ({ club }) => ({
    content: [{ type: 'text', text: schedule.get(club) ?? 'Клуб не найден' }],
  }));
  const transport = new StreamableHTTPServerTransport({ sessionIdGenerator: undefined, enableJsonResponse: true });
  res.on('close', () => { void transport.close(); void server.close(); });
  try {
    await server.connect(transport);
    await transport.handleRequest(req, res);
  } catch (error) {
    console.error(error.message);
    if (!res.headersSent) res.writeHead(500).end();
  }
});

http.listen(port, '127.0.0.1', () => console.log(`MCP replica listening on 127.0.0.1:${port}`));
