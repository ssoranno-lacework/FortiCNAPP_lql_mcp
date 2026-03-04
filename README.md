## MCP Server
The server runs as an MCP (Model Context Protocol) tool that provides FortiCNAPP LQL Generation capabilities, in AI CLI agent (Claude Code, Gemini CLI, etc.)

## Project Setup

This MCP server requires Lacework credentials via environment variables.

### 1) Environment Configuration
Create a `.env` file with required Lacework credentials:
```
LW_ACCOUNT=your-account-name
LW_KEY_ID=your-key-id
LW_SECRET=your-secret-key
LW_SUBACCOUNT=optional-subaccount
LW_EXPIRY=3600
```

The server loads `.env` automatically via `python-dotenv`.

## Run with Python (local)

### Create and Setup Virtual Environment
```bash
# Create new virtual environment
python3.11 -m venv mcpvenv

# Activate the environment
source mcpvenv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

### Run the Application
```bash
python3.11 lql_mcp_server.py
```

## Run with Docker

### Docker Compose (recommended)
Build + run the MCP server:
```bash
docker compose build
docker compose run --rm lql-mcp
```

Note: this MCP server communicates over stdio, so Compose enables `tty`/`stdin_open`.

### Plain Docker
```bash
docker build -t forticnapp-lql-mcp:local .
docker run --rm -it --env-file .env forticnapp-lql-mcp:local
```

### Deactivate Environment
```bash
deactivate
```

## Project Structure
```
.
├── lql_mcp_server.py      # Main MCP server
├── requirements.txt       # Python dependencies
├── Dockerfile
├── docker-compose.yml
└── README.md
```

## Development Workflow
1. Activate virtual environment
2. Make changes to code
3. Test mcp server
4. Deactivate when done: `deactivate`

## Acknowledgments

This project builds on the work of Sam Vuillaume's lacework_mcp: https://github.com/svuillaume/lacework_mcp/tree/main
