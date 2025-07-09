# Mobility Decision Agent API

A FastAPI application for mobility decision making.

## Prerequisites

- Python 3.7 or higher
- pip (Python package installer)

## Setup and Installation

### 1. Create a Virtual Environment

```bash
# Create virtual environment
python3 -m venv venv

# Activate virtual environment
# On macOS/Linux:
source venv/bin/activate

# On Windows:
# venv\Scripts\activate
```

### 2. Install Dependencies

```bash
pip install -r requirements.txt
```

This will install:
- FastAPI - Web framework
- Uvicorn - ASGI server
- Pydantic - Data validation
- Pydantic-settings - Configuration management

### 3. Run the Server

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

The server will start at: http://localhost:8000

## API Endpoints

### Health Check
- **GET** `/` - Root endpoint
- **GET** `/health` - Health check endpoint

### Example Endpoint
- **POST** `/example` - Example endpoint with request/response validation

## Interactive Documentation

Once the server is running, you can access:

- **Swagger UI**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc

## Testing the API

### Using curl

```bash
# Test health endpoint
curl http://localhost:8000/health

# Test example endpoint
curl -X POST "http://localhost:8000/example" \
     -H "Content-Type: application/json" \
     -d '{"name": "John", "age": 30}'
```

### Expected Response Examples

**Health Check:**
```json
{
  "status": "healthy",
  "message": "API is operational"
}
```

**Example Endpoint:**
```json
{
  "message": "Hello John!",
  "name": "John",
  "age": 30
}
```

## Development

### Project Structure

```
mobility-decision-agent/
├── app/
│   ├── main.py             # FastAPI application
│   ├── config.py           # Application configuration
│   └── orchestrator_agent/ # Agent modules
├── requirements.txt        # Python dependencies
├── .gitignore             # Git ignore rules
├── venv/                  # Virtual environment (created after setup)
└── README.md              # This file
```

### Adding New Features

1. Create new endpoints in `app/main.py`
2. Add new Pydantic models for request/response validation
3. Add configuration variables in `app/config.py`
4. Update this README with new endpoint documentation

## Deactivating Virtual Environment

When you're done working on the project:

```bash
deactivate
```

## Troubleshooting

### Common Issues

**"uvicorn: command not found"**
- Make sure your virtual environment is activated
- Ensure dependencies are installed: `pip install -r requirements.txt`

**"Port already in use"**
- Change the port: `uvicorn main:app --reload --port 8001`
- Or kill the process using the port

**"Module not found"**
- Activate your virtual environment: `source venv/bin/activate`
- Install dependencies: `pip install -r requirements.txt` 