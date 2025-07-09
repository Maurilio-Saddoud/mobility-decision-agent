from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.orchestrator_agent.routes import router as orchestrator_router
import logging

# Configure logging - INFO level to see our logs but not all the debug noise
logging.basicConfig(level=logging.INFO, format='%(levelname)s:%(name)s:%(message)s')

# Create FastAPI instance
app = FastAPI(
    title="Mobility Decision Agent API",
    description="A FastAPI application for mobility decision making",
    version="1.0.0"
)

# Include orchestrator agent routes
app.include_router(orchestrator_router, prefix="/orchestrator_agent", tags=["Mobility Agent"])

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],  # Your frontend URL
    allow_credentials=True,
    allow_methods=["*"],  # Allows all methods
    allow_headers=["*"],  # Allows all headers
)

# Run the app
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        app, 
        host="0.0.0.0", 
        port=8000,
        log_level="info",
        reload=True
    ) 