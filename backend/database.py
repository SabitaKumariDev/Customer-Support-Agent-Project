"""
Database models and SQLite setup for AcmeCloud Support Agent
"""
import aiosqlite
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field
from enum import Enum
import uuid

# Database path
DB_PATH = Path(__file__).parent / "acmecloud.db"

class UserRole(str, Enum):
    END_USER = "end_user"
    SUPPORT_AGENT = "support_agent"
    MANAGER = "manager"

class ApprovalStatus(str, Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"

class TicketStatus(str, Enum):
    OPEN = "open"
    IN_PROGRESS = "in_progress"
    RESOLVED = "resolved"
    CLOSED = "closed"

# Pydantic Models
class ChatMessage(BaseModel):
    session_id: str
    user_id: str
    role: UserRole
    message: str

class ChatResponse(BaseModel):
    session_id: str
    response: str
    citations: List[str] = []
    next_steps: List[str] = []
    requires_otp: bool = False
    otp_action: Optional[str] = None
    requires_approval: bool = False
    approval_id: Optional[str] = None
    tool_calls: List[Dict[str, Any]] = []

class ApprovalRequest(BaseModel):
    approval_id: str
    manager_id: str
    approve: bool
    reason: Optional[str] = None

class ApprovalResponse(BaseModel):
    approval_id: str
    status: ApprovalStatus
    result: Optional[str] = None

class AuditEntry(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    timestamp: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    session_id: str
    user_id: str
    action_type: str  # retrieve, tool_call, approval, response, failure
    action_details: Dict[str, Any]
    success: bool
    error_message: Optional[str] = None

class PendingApproval(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    session_id: str
    user_id: str
    action_type: str  # refund, cancel_subscription
    action_params: Dict[str, Any]
    status: ApprovalStatus = ApprovalStatus.PENDING
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    resolved_at: Optional[str] = None
    resolved_by: Optional[str] = None
    resolution_reason: Optional[str] = None

class Ticket(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    session_id: str
    user_id: str
    subject: str
    description: str
    status: TicketStatus = TicketStatus.OPEN
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    updated_at: Optional[str] = None
    assigned_to: Optional[str] = None

class OTPVerification(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    session_id: str
    user_id: str
    action_type: str
    otp_code: str = Field(default_factory=lambda: str(uuid.uuid4())[:6].upper())
    verified: bool = False
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    expires_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

# Database initialization
async def init_db():
    """Initialize SQLite database with required tables"""
    async with aiosqlite.connect(DB_PATH) as db:
        # Audit log table
        await db.execute('''
            CREATE TABLE IF NOT EXISTS audit_log (
                id TEXT PRIMARY KEY,
                timestamp TEXT NOT NULL,
                session_id TEXT NOT NULL,
                user_id TEXT NOT NULL,
                action_type TEXT NOT NULL,
                action_details TEXT NOT NULL,
                success INTEGER NOT NULL,
                error_message TEXT
            )
        ''')
        
        # Pending approvals table
        await db.execute('''
            CREATE TABLE IF NOT EXISTS pending_approvals (
                id TEXT PRIMARY KEY,
                session_id TEXT NOT NULL,
                user_id TEXT NOT NULL,
                action_type TEXT NOT NULL,
                action_params TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending',
                created_at TEXT NOT NULL,
                resolved_at TEXT,
                resolved_by TEXT,
                resolution_reason TEXT
            )
        ''')
        
        # Tickets table
        await db.execute('''
            CREATE TABLE IF NOT EXISTS tickets (
                id TEXT PRIMARY KEY,
                session_id TEXT NOT NULL,
                user_id TEXT NOT NULL,
                subject TEXT NOT NULL,
                description TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'open',
                created_at TEXT NOT NULL,
                updated_at TEXT,
                assigned_to TEXT
            )
        ''')
        
        # OTP verifications table
        await db.execute('''
            CREATE TABLE IF NOT EXISTS otp_verifications (
                id TEXT PRIMARY KEY,
                session_id TEXT NOT NULL,
                user_id TEXT NOT NULL,
                action_type TEXT NOT NULL,
                otp_code TEXT NOT NULL,
                verified INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                expires_at TEXT NOT NULL
            )
        ''')
        
        # Session state table (for tracking conversation context)
        await db.execute('''
            CREATE TABLE IF NOT EXISTS session_state (
                session_id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                state TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
        ''')
        
        await db.commit()

# Database operations
class Database:
    @staticmethod
    async def log_audit(entry: AuditEntry):
        """Log an audit entry"""
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute('''
                INSERT INTO audit_log (id, timestamp, session_id, user_id, action_type, action_details, success, error_message)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ''', (entry.id, entry.timestamp, entry.session_id, entry.user_id, entry.action_type, 
                  json.dumps(entry.action_details), 1 if entry.success else 0, entry.error_message))
            await db.commit()
    
    @staticmethod
    async def get_audit_logs(limit: int = 100) -> List[Dict]:
        """Get recent audit logs"""
        async with aiosqlite.connect(DB_PATH) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute('''
                SELECT * FROM audit_log ORDER BY timestamp DESC LIMIT ?
            ''', (limit,)) as cursor:
                rows = await cursor.fetchall()
                return [dict(row) for row in rows]
    
    @staticmethod
    async def create_approval(approval: PendingApproval) -> PendingApproval:
        """Create a pending approval"""
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute('''
                INSERT INTO pending_approvals (id, session_id, user_id, action_type, action_params, status, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', (approval.id, approval.session_id, approval.user_id, approval.action_type,
                  json.dumps(approval.action_params), approval.status, approval.created_at))
            await db.commit()
        return approval
    
    @staticmethod
    async def get_pending_approvals() -> List[Dict]:
        """Get all pending approvals"""
        async with aiosqlite.connect(DB_PATH) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute('''
                SELECT * FROM pending_approvals WHERE status = 'pending' ORDER BY created_at DESC
            ''') as cursor:
                rows = await cursor.fetchall()
                return [dict(row) for row in rows]
    
    @staticmethod
    async def get_approval_by_id(approval_id: str) -> Optional[Dict]:
        """Get approval by ID"""
        async with aiosqlite.connect(DB_PATH) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute('SELECT * FROM pending_approvals WHERE id = ?', (approval_id,)) as cursor:
                row = await cursor.fetchone()
                return dict(row) if row else None
    
    @staticmethod
    async def resolve_approval(approval_id: str, status: ApprovalStatus, resolved_by: str, reason: Optional[str] = None):
        """Resolve a pending approval"""
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute('''
                UPDATE pending_approvals 
                SET status = ?, resolved_at = ?, resolved_by = ?, resolution_reason = ?
                WHERE id = ?
            ''', (status, datetime.now(timezone.utc).isoformat(), resolved_by, reason, approval_id))
            await db.commit()
    
    @staticmethod
    async def create_ticket(ticket: Ticket) -> Ticket:
        """Create a support ticket"""
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute('''
                INSERT INTO tickets (id, session_id, user_id, subject, description, status, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', (ticket.id, ticket.session_id, ticket.user_id, ticket.subject, ticket.description, 
                  ticket.status, ticket.created_at))
            await db.commit()
        return ticket
    
    @staticmethod
    async def create_otp(otp: OTPVerification) -> OTPVerification:
        """Create an OTP verification record"""
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute('''
                INSERT INTO otp_verifications (id, session_id, user_id, action_type, otp_code, verified, created_at, expires_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ''', (otp.id, otp.session_id, otp.user_id, otp.action_type, otp.otp_code, 
                  0, otp.created_at, otp.expires_at))
            await db.commit()
        return otp
    
    @staticmethod
    async def verify_otp(session_id: str, action_type: str, otp_code: str) -> bool:
        """Verify an OTP code"""
        async with aiosqlite.connect(DB_PATH) as db:
            async with db.execute('''
                SELECT * FROM otp_verifications 
                WHERE session_id = ? AND action_type = ? AND otp_code = ? AND verified = 0
            ''', (session_id, action_type, otp_code)) as cursor:
                row = await cursor.fetchone()
                if row:
                    await db.execute('''
                        UPDATE otp_verifications SET verified = 1 WHERE session_id = ? AND action_type = ? AND otp_code = ?
                    ''', (session_id, action_type, otp_code))
                    await db.commit()
                    return True
        return False
    
    @staticmethod
    async def get_pending_otp(session_id: str, action_type: str) -> Optional[str]:
        """Get pending OTP code for session and action"""
        async with aiosqlite.connect(DB_PATH) as db:
            async with db.execute('''
                SELECT otp_code FROM otp_verifications 
                WHERE session_id = ? AND action_type = ? AND verified = 0
                ORDER BY created_at DESC LIMIT 1
            ''', (session_id, action_type)) as cursor:
                row = await cursor.fetchone()
                if row:
                    return row[0]
        return None
    
    @staticmethod
    async def get_session_state(session_id: str) -> Optional[Dict]:
        """Get session state"""
        async with aiosqlite.connect(DB_PATH) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute('SELECT * FROM session_state WHERE session_id = ?', (session_id,)) as cursor:
                row = await cursor.fetchone()
                if row:
                    result = dict(row)
                    result['state'] = json.loads(result['state'])
                    return result
        return None
    
    @staticmethod
    async def update_session_state(session_id: str, user_id: str, state: Dict):
        """Update or create session state"""
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute('''
                INSERT OR REPLACE INTO session_state (session_id, user_id, state, updated_at)
                VALUES (?, ?, ?, ?)
            ''', (session_id, user_id, json.dumps(state), datetime.now(timezone.utc).isoformat()))
            await db.commit()
