#!/usr/bin/env node

const { spawn } = require('node:child_process');
const fs = require('node:fs');
const readline = require('node:readline');

const proxyPath =
  process.env.NOTION_MCP_PROXY ||
  'C:/Users/Administrator/.dsh/mcp/notion-bridge/node_modules/mcp-remote/dist/proxy.js';
const remoteUrl = process.env.NOTION_MCP_URL || 'https://mcp.notion.com/mcp';

function usage() {
  console.error(
    [
      'Usage:',
      '  node tools/notion_mcp_call.cjs tools [tool-name-filter]',
      '  node tools/notion_mcp_call.cjs call <tool-name> <json-arguments>',
      '  node tools/notion_mcp_call.cjs call-file <tool-name> <json-file>',
      '  node tools/notion_mcp_call.cjs create-pages <parent-page-id> <title=path> [...]',
      '  node tools/notion_mcp_call.cjs create-db-pages <database-id> <title-property> <title=path> [...]',
      '  node tools/notion_mcp_call.cjs fetch <page-or-resource-id-or-url>',
      '  node tools/notion_mcp_call.cjs search <query>',
    ].join('\n'),
  );
}

function textContent(result) {
  if (result && Array.isArray(result.content)) {
    const text = result.content
      .filter((item) => item && item.type === 'text')
      .map((item) => item.text)
      .join('\n');
    if (text) return text;
  }
  return JSON.stringify(result, null, 2);
}

async function main() {
  const [operation, ...args] = process.argv.slice(2);
  if (!operation) {
    usage();
    process.exitCode = 2;
    return;
  }

  const child = spawn(process.execPath, [proxyPath, remoteUrl], {
    stdio: ['pipe', 'pipe', 'pipe'],
    windowsHide: true,
  });

  const pending = new Map();
  let nextId = 1;
  let stderrTail = '';

  const rl = readline.createInterface({ input: child.stdout });
  rl.on('line', (line) => {
    const trimmed = line.trim();
    if (!trimmed.startsWith('{')) return;
    let message;
    try {
      message = JSON.parse(trimmed);
    } catch {
      return;
    }
    if (!message || message.jsonrpc !== '2.0' || !Object.hasOwn(message, 'id')) {
      return;
    }
    const waiter = pending.get(message.id);
    if (!waiter) return;
    pending.delete(message.id);
    clearTimeout(waiter.timer);
    if (message.error) {
      waiter.reject(new Error(JSON.stringify(message.error)));
    } else {
      waiter.resolve(message.result);
    }
  });

  child.stderr.on('data', (chunk) => {
    stderrTail = (stderrTail + chunk.toString()).slice(-4000);
  });

  const exited = new Promise((resolve) => {
    child.on('exit', (code, signal) => resolve({ code, signal }));
  });

  function request(method, params = {}, timeoutMs = 120000) {
    const id = nextId++;
    return new Promise((resolve, reject) => {
      const timer = setTimeout(() => {
        pending.delete(id);
        reject(new Error(`Timed out waiting for ${method}`));
      }, timeoutMs);
      pending.set(id, { resolve, reject, timer });
      child.stdin.write(
        `${JSON.stringify({ jsonrpc: '2.0', id, method, params })}\n`,
      );
    });
  }

  try {
    await request('initialize', {
      protocolVersion: '2025-06-18',
      capabilities: {},
      clientInfo: { name: 'xiaoban-notion-client', version: '1.0.0' },
    });
    child.stdin.write(
      `${JSON.stringify({
        jsonrpc: '2.0',
        method: 'notifications/initialized',
        params: {},
      })}\n`,
    );

    let result;
    if (operation === 'tools') {
      result = await request('tools/list');
      const filter = (args[0] || '').toLowerCase();
      const tools = result.tools.filter(
        (tool) =>
          !filter ||
          tool.name.toLowerCase().includes(filter) ||
          String(tool.title || '').toLowerCase().includes(filter),
      );
      result = { tools };
    } else if (operation === 'call') {
      if (!args[0] || !args[1]) {
        usage();
        process.exitCode = 2;
        return;
      }
      result = await request('tools/call', {
        name: args[0],
        arguments: JSON.parse(args[1]),
      });
    } else if (operation === 'call-file') {
      if (!args[0] || !args[1]) {
        usage();
        process.exitCode = 2;
        return;
      }
      result = await request('tools/call', {
        name: args[0],
        arguments: JSON.parse(fs.readFileSync(args[1], 'utf8')),
      });
    } else if (operation === 'create-pages') {
      if (!args[0] || args.length < 2) {
        usage();
        process.exitCode = 2;
        return;
      }
      const pages = args.slice(1).map((item) => {
        const separator = item.indexOf('=');
        if (separator <= 0 || separator === item.length - 1) {
          throw new Error(`Invalid title=path argument: ${item}`);
        }
        const title = item.slice(0, separator);
        const path = item.slice(separator + 1);
        return {
          properties: { title },
          content: fs.readFileSync(path, 'utf8'),
        };
      });
      result = await request('tools/call', {
        name: 'notion-create-pages',
        arguments: {
          parent: { type: 'page_id', page_id: args[0] },
          pages,
        },
      });
    } else if (operation === 'create-db-pages') {
      if (!args[0] || !args[1] || args.length < 3) {
        usage();
        process.exitCode = 2;
        return;
      }
      const titleProperty = args[1];
      const pages = args.slice(2).map((item) => {
        const separator = item.indexOf('=');
        if (separator <= 0 || separator === item.length - 1) {
          throw new Error(`Invalid title=path argument: ${item}`);
        }
        const title = item.slice(0, separator);
        const path = item.slice(separator + 1);
        return {
          properties: { [titleProperty]: title },
          content: fs.readFileSync(path, 'utf8'),
        };
      });
      result = await request('tools/call', {
        name: 'notion-create-pages',
        arguments: {
          parent: { type: 'database_id', database_id: args[0] },
          pages,
        },
      });
    } else if (operation === 'fetch') {
      if (!args[0]) {
        usage();
        process.exitCode = 2;
        return;
      }
      result = await request('tools/call', {
        name: 'notion-fetch',
        arguments: { id: args[0] },
      });
    } else if (operation === 'search') {
      if (!args[0]) {
        usage();
        process.exitCode = 2;
        return;
      }
      result = await request('tools/call', {
        name: 'notion-search',
        arguments: { query: args[0], page_size: 20 },
      });
    } else {
      usage();
      process.exitCode = 2;
      return;
    }

    console.log(textContent(result));
  } catch (error) {
    if (stderrTail.trim()) {
      console.error(stderrTail.trim());
    }
    throw error;
  } finally {
    child.stdin.end();
    const timer = setTimeout(() => child.kill(), 1000);
    await exited;
    clearTimeout(timer);
  }
}

main().catch((error) => {
  console.error(error.stack || String(error));
  process.exitCode = 1;
});
