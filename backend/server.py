from fastapi import FastAPI, APIRouter, HTTPException, BackgroundTasks
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
import os
import logging
from pathlib import Path
from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
import uuid
from datetime import datetime, timezone
import json

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

from database import (
    Database, init_db, ChatMessage, ChatResponse, ApprovalRequest, ApprovalResponse,
    ApprovalStatus, UserRole, AuditEntry
)
from rag import knowledge_base
from agent import SupportAgent

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Get API key
API_KEY = os.environ.get('OPENAI_API_KEY', '')
# Create the main app
app = FastAPI(
    title="AcmeCloud Customer Support Agent",
    description="RAG-powered support agent with HITL safety patterns",
    version="1.0.0"
)

# Create a router with the /api prefix
api_router = APIRouter(prefix="/api")

# Global agent instance
support_agent: Optional[SupportAgent] = None

@app.on_event("startup")
async def startup():
    """Initialize database and RAG on startup"""
    global support_agent
    
    await init_db()
    logger.info("Database initialized")
    
    # Initialize knowledge base (using simple embeddings, no API key needed)
    await knowledge_base.initialize()
    logger.info("Knowledge base initialized")
    
    if API_KEY:
        support_agent = SupportAgent(API_KEY)
        logger.info("Support agent initialized")
    else:
        logger.warning("No API key found - agent features will be limited")

# Request/Response Models
class ChatRequest(BaseModel):
    session_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    user_id: str
    role: str = Field(default="end_user")
    message: str

class HealthResponse(BaseModel):
    status: str
    timestamp: str
    components: Dict[str, str]

# Health endpoint
@api_router.get("/health", response_model=HealthResponse)
async def health_check():
    """Health check endpoint"""
    components = {
        "database": "healthy",
        "rag": "healthy" if knowledge_base._initialized else "not_initialized",
        "agent": "healthy" if support_agent else "not_initialized"
    }
    
    return HealthResponse(
        status="healthy" if all(v == "healthy" for v in components.values()) else "degraded",
        timestamp=datetime.now(timezone.utc).isoformat(),
        components=components
    )

# Chat endpoint
@api_router.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    """Process a chat message"""
    if not support_agent:
        raise HTTPException(status_code=503, detail="Support agent not initialized. Please check API key configuration.")
    
    try:
        # Log incoming message
        await Database.log_audit(AuditEntry(
            session_id=request.session_id,
            user_id=request.user_id,
            action_type="incoming_message",
            action_details={"message": request.message, "role": request.role},
            success=True
        ))
        
        # Process message
        result = await support_agent.process_message(
            session_id=request.session_id,
            user_id=request.user_id,
            role=request.role,
            message=request.message
        )
        
        return ChatResponse(**result)
    
    except Exception as e:
        logger.error(f"Chat error: {e}")
        
        # Log error
        await Database.log_audit(AuditEntry(
            session_id=request.session_id,
            user_id=request.user_id,
            action_type="chat_error",
            action_details={"message": request.message, "error": str(e)},
            success=False,
            error_message=str(e)
        ))
        
        raise HTTPException(status_code=500, detail=str(e))

# Approval endpoint
@api_router.post("/approve", response_model=ApprovalResponse)
async def approve_action(request: ApprovalRequest):
    """Approve or reject a pending action (manager only)"""
    # Get approval
    approval = await Database.get_approval_by_id(request.approval_id)
    
    if not approval:
        raise HTTPException(status_code=404, detail="Approval not found")
    
    if approval["status"] != "pending":
        raise HTTPException(status_code=400, detail=f"Approval already {approval['status']}")
    
    # Resolve approval
    new_status = ApprovalStatus.APPROVED if request.approve else ApprovalStatus.REJECTED
    await Database.resolve_approval(
        request.approval_id,
        new_status,
        request.manager_id,
        request.reason
    )
    
    # Log the action
    await Database.log_audit(AuditEntry(
        session_id=approval["session_id"],
        user_id=request.manager_id,
        action_type="approval_decision",
        action_details={
            "approval_id": request.approval_id,
            "decision": "approved" if request.approve else "rejected",
            "reason": request.reason
        },
        success=True
    ))
    
    result_message = None
    if request.approve:
        # Execute the approved action
        action_type = approval["action_type"]
        action_params = json.loads(approval["action_params"]) if isinstance(approval["action_params"], str) else approval["action_params"]
        
        if action_type == "refund":
            from tools import MockBilling
            result = await MockBilling.process_refund(
                approval["user_id"], 
                49.99,  # Default amount
                "Approved refund request"
            )
            result_message = f"Refund processed: {result.data}" if result.success else f"Refund failed: {result.error}"
        
        elif action_type == "cancel_subscription":
            from tools import MockBilling
            result = await MockBilling.cancel_subscription(
                approval["user_id"],
                "Approved cancellation request"
            )
            result_message = f"Subscription cancelled: {result.data}" if result.success else f"Cancellation failed: {result.error}"
    
    return ApprovalResponse(
        approval_id=request.approval_id,
        status=new_status,
        result=result_message
    )

# Get pending approvals
@api_router.get("/approvals")
async def get_pending_approvals():
    """Get all pending approvals (for manager dashboard)"""
    approvals = await Database.get_pending_approvals()
    
    # Parse action_params for each approval
    for approval in approvals:
        if isinstance(approval.get("action_params"), str):
            approval["action_params"] = json.loads(approval["action_params"])
    
    return {"approvals": approvals}

# Audit endpoint
@api_router.get("/audit")
async def get_audit_log(limit: int = 100):
    """Get audit log entries"""
    logs = await Database.get_audit_logs(limit)
    
    # Parse action_details JSON
    for log in logs:
        if isinstance(log.get("action_details"), str):
            log["action_details"] = json.loads(log["action_details"])
    
    return {"audit_log": logs}

# Verify OTP endpoint
@api_router.post("/verify-otp")
async def verify_otp(session_id: str, action_type: str, otp_code: str):
    """Verify an OTP code"""
    verified = await Database.verify_otp(session_id, action_type, otp_code)
    
    await Database.log_audit(AuditEntry(
        session_id=session_id,
        user_id="system",
        action_type="otp_verification",
        action_details={"action_type": action_type, "verified": verified},
        success=verified
    ))
    
    return {"verified": verified}

# Get KB documents list
@api_router.get("/kb/documents")
async def get_kb_documents():
    """Get list of knowledge base documents"""
    return {"documents": knowledge_base.get_document_titles()}

# Get single KB document content
@api_router.get("/kb/documents/{doc_name}")
async def get_kb_document(doc_name: str):
    """Get content of a specific knowledge base document"""
    content = knowledge_base.get_document_content(doc_name)
    if content:
        return {"title": doc_name, "content": content}
    raise HTTPException(status_code=404, detail=f"Document '{doc_name}' not found")

# Root endpoint
@api_router.get("/")
async def root():
    return {"message": "AcmeCloud Support Agent API", "version": "1.0.0"}

# Include the router in the main app
app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get('CORS_ORIGINS', '*').split(','),
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.on_event("shutdown")
async def shutdown():
    logger.info("Shutting down...")
