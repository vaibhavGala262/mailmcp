import asyncio
from fastmcp import Client
from dotenv import load_dotenv

load_dotenv()

from server import mcp

async def main():
    async with Client(mcp) as client:
        tools = await client.list_tools()
        print("Tools:", [t.name for t in tools])

        result = await client.call_tool("send_email", {
            "to": "vaibhavgala163@gmail.com",
            "subject": "Hello from MCP!",
            "body": "This was sent via Gmail SMTP from my Email MCP server to vaibhavgala163@gmail.com."
        })
        print("Result:", result)

asyncio.run(main())
