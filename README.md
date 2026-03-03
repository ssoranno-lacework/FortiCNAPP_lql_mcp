## MCP Server
The server runs as an MCP (Model Context Protocol) tool that provides FortiCNAPP LQL Generation capabilities, in AI CLI agent (Claude Code, Gemini CLI, etc.)

## Project Setup

### Pre requisite
# Check for current venv

echo $VIRTUAL_ENV

### 1. Create and Setup Virtual Environment
```bash
# Create new virtual environment
python3.11 -m venv mcpvenv

# Activate the environment
source mcpvenv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

### 2. Environment Configuration
Create a `.env` file with required Lacework credentials:
```
LW_ACCOUNT=your-account-name
LW_KEY_ID=your-key-id
LW_SECRET=your-secret-key
LW_SUBACCOUNT=optional-subaccount
LW_EXPIRY=3600
```

### 3. Run the Application
```bash
# Run your script
python3.11 your_script.py

# Or run MCP server directly
python3.11 server.py

# Or with full path
~/.venv/bin/python3.11 server.py
```

### 4. Deactivate Environment
```bash
deactivate
```

## Project Structure
```
lacework_mcp/
├── .env                    # Environment variables (not in git)
├── .gitignore             # Git ignore file
├── requirements.txt       # Python dependencies
├── lql_mcp_server.py.py             # Main MCP server
├── mcpvenv/              # Virtual environment (not in git)
│   ├── bin/
│   │   └── activate
│   └── lib/
└── README.md             # This file
```

## Development Workflow
1. Activate virtual environment
2. Make changes to code
3. Test mcp server
4. Deactivate when done: `deactivate`

## Acknowledgments

This project builds on the work of Sam Vuillaume's lacework_mcp: https://github.com/svuillaume/lacework_mcp/tree/main
