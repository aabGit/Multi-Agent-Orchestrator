from mcp.server.mcpserver import MCPServer

from orchestrator.tools import fetch_url, web_search

mcp = MCPServer("orchestrator-tools")


@mcp.tool()
def search_web(query: str) -> str:
    """Search the web for the orchestrator's researcher agent."""
    hits = web_search(query)
    return "\n".join(f"- {h['title']} | {h['url']}\n  {h['snippet']}" for h in hits) or "No results."


@mcp.tool()
def fetch_page(url: str) -> str:
    """Fetch and clean a web page."""
    try:
        return fetch_url(url)
    except Exception as exc:
        return f"Could not fetch {url}: {exc}"


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
