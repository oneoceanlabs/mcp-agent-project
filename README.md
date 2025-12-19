# 🌤️ Autonomous Morning Briefing Agent with MCP and n8n

A fully functional AI agent that checks weather, reviews your calendar, and sends personalized daily briefings using **MCP (Model Context Protocol)** servers and **n8n** workflow automation.

## 📋 Table of Contents

- [Overview](#overview)
- [Architecture](#architecture)
- [Prerequisites](#prerequisites)
- [Quick Start (5 Minutes)](#quick-start-5-minutes)
- [Detailed Setup Guide](#detailed-setup-guide)
- [Testing Your Setup](#testing-your-setup)
- [Configuring n8n](#configuring-n8n)
- [Customization](#customization)
- [Troubleshooting](#troubleshooting)
- [Production Deployment](#production-deployment)

## Overview

This project demonstrates how to build a **production-ready AI agent** that:

1. ⏰ **Triggers automatically** on a daily schedule
2. 🌡️ **Fetches real weather data** via MCP Weather Server
3. 📅 **Checks calendar events** via MCP Calendar Server
4. 🤔 **Reasons about conflicts** (e.g., outdoor events + bad weather)
5. 📧 **Sends personalized briefings** with smart recommendations

**What makes this "agentic":** The LLM autonomously decides which tools to call and in what order based on the task—you don't hardcode the logic.

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                     n8n Workflow Engine                         │
│                                                                 │
│  ┌──────────────┐     ┌─────────────────┐     ┌───────────────┐ │
│  │    Daily     │───▶│    AI Agent      │───▶│  Send Email/  │ │
│  │   Trigger    │     │   (GPT-4/Claude)│     │    Slack      │ │
│  └──────────────┘     └────────┬────────┘     └───────────────┘ │
│                                │                                │
│                                │ MCP Tool Calls                 │
│                                ▼                                │
│              ┌─────────────────┴────────────────┐               │
│              │                                  │               │
│              ▼                                  ▼               │
│     ┌─────────────────┐               ┌─────────────────┐       │
│     │  Weather MCP    │               │  Calendar MCP   │       │
│     │    Server       │               │    Server       │       │
│     │  (Port 8000)    │               │  (Port 8001)    │       │
│     └────────┬────────┘               └────────┬────────┘       │
└──────────────┼─────────────────────────────────┼────────────────┘
               │                                 │
               ▼                                 ▼
      ┌─────────────────┐               ┌─────────────────┐
      │  OpenWeatherMap │               │  Mock Calendar  │
      │      API        │               │  (or Google)    │
      └─────────────────┘               └─────────────────┘
```

## Prerequisites

Before you begin, ensure you have:

- **Docker & Docker Compose** - [Install Docker](https://docs.docker.com/get-docker/)
- **OpenWeatherMap API Key** (free) - [Get API Key](https://openweathermap.org/api)
- **OpenAI API Key** - [Get API Key](https://platform.openai.com/api-keys)
- **~10 minutes** for initial setup

> **Note:** The calendar uses mock data by default. For real Google Calendar integration, you'll also need Google Cloud OAuth credentials (see `.env.example` for details).

## Quick Start (5 Minutes)

### Step 1: Clone and Configure

```bash
# Clone or create project directory
mkdir mcp-agent-project && cd mcp-agent-project

# Copy environment template
cp .env.example .env

# Edit .env with your API keys
nano .env  # or use your preferred editor
```

**Required in `.env`:**
```bash
OPENWEATHER_API_KEY=your_actual_api_key_here
OPENAI_API_KEY=your_openai_api_key_here
N8N_PASSWORD=choose_a_secure_password
```

### Step 2: Start Services

```bash
# Build and start all services
docker-compose up -d

# Check status
docker-compose ps
```

Expected output:
```
NAME           STATUS         PORTS
weather-mcp    Up (healthy)   0.0.0.0:8000->8000/tcp
calendar-mcp   Up (healthy)   0.0.0.0:8001->8001/tcp
n8n            Up             0.0.0.0:5678->5678/tcp
```

### Step 3: Open n8n and Import Workflow

1. Open **http://localhost:5678** in your browser
2. Login with `admin` / `your_password` (from .env)
3. Click the 3 dots on the upper task bar → **Import from file...**
4. Select `n8n-workflow.json`
5. **Configure credentials** (see next section)

### Step 4: Configure Credentials

In the imported workflow, you'll need to set up:

#### OpenAI Credentials:
1. Click on **"OpenAI Chat Model"** node
2. Click **"Create new credential"**
3. Enter your OpenAI API key
4. Save

#### Email Credentials (for notifications):
1. Click on **"Send High Priority Email"** node
2. Click **"Create new credential"**
3. Configure SMTP settings (Gmail, SendGrid, etc.)
4. Update the recipient email address

> **Note for Gmail:** You'll need to enable the Gmail API in Google Cloud Console first. Visit `https://console.developers.google.com/apis/api/gmail.googleapis.com/overview` and click "Enable API".

### Step 5: Test the Workflow

1. Click **"Execute Workflow"** button
2. Watch the execution flow through each node
3. Check your email for the briefing!

## Detailed Setup Guide

### Project Structure

```
mcp-agent-project/
├── servers/
│   ├── weather_server.py    # Weather MCP server
│   └── calendar_server.py   # Calendar MCP server
├── docker-compose.yml       # Full stack orchestration
├── Dockerfile.mcp           # Container for MCP servers
├── requirements.txt         # Python dependencies
├── n8n-workflow.json        # Importable n8n workflow
├── .env.example             # Environment template
└── README.md                # This file
```

### MCP Server Details

#### Weather Server (Port 8000)

**Available Tools:**
| Tool | Description | Parameters |
|------|-------------|------------|
| `get_forecast` | Get weather for a city | `city: string` |
| `get_forecast_multi` | Get weather for multiple cities | `cities: list[string]` |
| `check_outdoor_conditions` | Check if conditions are good for outdoor activities | `city: string` |

**Example Response:**
```json
{
  "city": "New York",
  "temperature": 22.5,
  "description": "Partly Cloudy",
  "humidity": 65,
  "suggestions": ["Nice weather for outdoor activities"],
  "status": "success"
}
```

#### Calendar Server (Port 8001)

**Available Tools:**
| Tool | Description | Parameters |
|------|-------------|------------|
| `check_events` | Get events for a date | `date: string (YYYY-MM-DD)` |
| `get_outdoor_events` | Get only outdoor events | `date: string` |
| `suggest_reschedule` | Suggest rescheduling | `event_title, reason, preferred_dates` |
| `get_free_slots` | Find available time slots | `date, duration_minutes` |

## Testing Your Setup

### Test MCP Servers Directly

```bash
# Test Weather Server health
curl http://localhost:8000/health

# Test Calendar Server health
curl http://localhost:8001/health
```

### Test with MCP Inspector (Development)

```bash
# Install MCP CLI if not already installed
pip install fastmcp

# Test weather server interactively
cd servers
fastmcp dev weather_server.py

# In the inspector, try:
# Tool: get_forecast
# Parameters: {"city": "New York"}
```

### View Container Logs

```bash
# All services
docker-compose logs -f

# Specific service
docker-compose logs -f weather-mcp
docker-compose logs -f n8n
```

## Configuring n8n

### Node Configuration Reference

| Node | What to Configure |
|------|------------------|
| **Daily Trigger** | Adjust schedule frequency as needed |
| **Set User Context** | Change default city from "Tampa" |
| **OpenAI Chat Model** | Add your OpenAI credentials |
| **Weather MCP Tools** | Endpoint: `http://weather-mcp:8000/mcp` |
| **Calendar MCP Tools** | Endpoint: `http://calendar-mcp:8001/mcp` |
| **Send Email** nodes | Add SMTP/Gmail credentials, update recipient |

### MCP Endpoint Reference

The MCP servers expose multiple endpoints for compatibility:

| Endpoint | Weather Server | Calendar Server | Description |
|----------|---------------|-----------------|-------------|
| **HTTP Streamable** | `http://weather-mcp:8000/mcp` | `http://calendar-mcp:8001/mcp` | Recommended for n8n |
| **Health Check** | `http://weather-mcp:8000/health` | `http://calendar-mcp:8001/health` | Docker health checks |

### Using Anthropic Claude Instead of OpenAI

1. Delete the "OpenAI Chat Model" node
2. Add "Anthropic Chat Model" node
3. Connect it to the AI Agent's "Chat Model" input
4. Configure with your Anthropic API key

## Customization

### Change the Briefing City

In the **"Set User Context"** node, modify:
```javascript
{
  "city": "London"  // Change from Tampa to your city
}
```

### Customize the AI Agent Prompt

In the **"Morning Briefing Agent"** node, edit:
- **System Message**: Change the agent's personality and instructions
- **User Prompt**: Modify what information to include in briefings

### Add More MCP Tools

1. Create a new server (copy and modify existing ones)
2. Add to `docker-compose.yml`
3. Add new MCP Tool node in n8n
4. Connect to the AI Agent

### Integrate Real Google Calendar

Replace the mock calendar with real Google Calendar:

1. Create Google Cloud project
2. Enable Calendar API
3. Set up OAuth credentials
4. Modify `calendar_server.py` to use `google-api-python-client`

## Troubleshooting

### Common Issues

#### "MCP server connection failed"

```bash
# Check if servers are running
docker-compose ps

# Check server logs
docker-compose logs weather-mcp

# Verify network connectivity from n8n container
docker-compose exec n8n curl http://weather-mcp:8000/health
docker-compose exec n8n curl http://calendar-mcp:8001/health
```

#### "Agent not calling tools"

Make sure the system prompt explicitly instructs the agent:
```
You MUST use the available tools to get real data.
Do not make assumptions - always call tools first.
```

#### "OPENWEATHER_API_KEY not found"

```bash
# Verify .env file exists and has the key
cat .env | grep OPENWEATHER

# Rebuild containers to pick up new env vars
docker-compose down
docker-compose up -d --build
```

#### Gmail API "Forbidden" Error

If you see "Gmail API has not been used in project..." error:
1. Click the link in the error message
2. Click **Enable API**
3. Wait 1-2 minutes for propagation
4. Retry in n8n

#### "Insufficient quota" (OpenAI)

This means your OpenAI account is out of credits. Either:
- Add billing credits at [platform.openai.com/account/billing](https://platform.openai.com/account/billing)
- Switch to Anthropic Claude or another LLM provider

### Reset Everything

```bash
# Stop and remove all containers and volumes
docker-compose down -v

# Rebuild from scratch
docker-compose up -d --build
```

## Production Deployment

### Security Checklist

- [ ] Change default n8n password
- [ ] Use HTTPS (set up reverse proxy with SSL)
- [ ] Set strong `N8N_ENCRYPTION_KEY`
- [ ] Restrict network access to MCP servers
- [ ] Use secrets management for API keys
- [ ] Enable n8n audit logging

### Kubernetes Deployment

See `k8s/` directory (if included) for Kubernetes manifests, or adapt the Docker Compose services to your K8s setup.

### Monitoring

Add health checks and monitoring:

```bash
# Check service health
curl http://localhost:8000/health  # Weather MCP
curl http://localhost:8001/health  # Calendar MCP
curl http://localhost:5678/healthz  # n8n
```

## 📚 Resources

- [MCP Protocol Specification](https://modelcontextprotocol.io/specification)
- [FastMCP Python SDK](https://github.com/jlowin/fastmcp)
- [n8n Documentation](https://docs.n8n.io/)
- [n8n MCP Integration Guide](https://docs.n8n.io/integrations/builtin/cluster-nodes/sub-nodes/n8n-nodes-langchain.toolmcp/)

## 🤝 Contributing

Contributions welcome! Please open an issue or PR.

## 📄 License

MIT License - feel free to use and modify.

---

**Built with ❤️ using MCP and n8n**

*Questions? Open an issue or reach out!*
