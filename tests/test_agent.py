"""
Tests for AcmeCloud Customer Support Agent
"""
import pytest
import asyncio
from pathlib import Path
import sys

# Add backend to path
sys.path.insert(0, str(Path(__file__).parent.parent / "backend"))

from database import Database, init_db, AuditEntry, PendingApproval, OTPVerification, Ticket, ApprovalStatus
from tools import MockCRM, MockBilling, MockTelemetry, MockTicketing, ToolResult

@pytest.fixture(scope="module")
def event_loop():
    """Create event loop for async tests"""
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()

@pytest.fixture(scope="module")
def db_setup(event_loop):
    """Initialize database before tests"""
    event_loop.run_until_complete(init_db())
    yield

def test_audit_logging(db_setup, event_loop):
    """Test audit log creation and retrieval"""
    async def run_test():
        entry = AuditEntry(
            session_id="test-session-audit",
            user_id="test-user",
            action_type="test_action",
            action_details={"test": "data"},
            success=True
        )
        
        await Database.log_audit(entry)
        logs = await Database.get_audit_logs(limit=10)
        
        assert len(logs) > 0
        assert any(log["session_id"] == "test-session-audit" for log in logs)
    
    event_loop.run_until_complete(run_test())

def test_approval_workflow(db_setup, event_loop):
    """Test approval creation and resolution"""
    async def run_test():
        import uuid
        approval = PendingApproval(
            id=str(uuid.uuid4()),
            session_id="test-session-approval",
            user_id="test-user",
            action_type="refund",
            action_params={"amount": 50.0}
        )
        
        created = await Database.create_approval(approval)
        assert created.id == approval.id
        
        # Get pending approvals
        pending = await Database.get_pending_approvals()
        assert any(a["id"] == approval.id for a in pending)
        
        # Resolve approval
        await Database.resolve_approval(approval.id, ApprovalStatus.APPROVED, "manager-1")
        
        # Check it's no longer pending
        pending = await Database.get_pending_approvals()
        assert not any(a["id"] == approval.id for a in pending)
    
    event_loop.run_until_complete(run_test())

def test_otp_verification(db_setup, event_loop):
    """Test OTP creation and verification"""
    async def run_test():
        import uuid
        otp = OTPVerification(
            id=str(uuid.uuid4()),
            session_id="test-session-otp-" + uuid.uuid4().hex[:6],
            user_id="test-user",
            action_type="password_reset"
        )
        
        await Database.create_otp(otp)
        
        # Verify with correct code
        verified = await Database.verify_otp(otp.session_id, "password_reset", otp.otp_code)
        assert verified is True
        
        # Verify again should fail (already used)
        verified_again = await Database.verify_otp(otp.session_id, "password_reset", otp.otp_code)
        assert verified_again is False
    
    event_loop.run_until_complete(run_test())

def test_mock_crm(db_setup, event_loop):
    """Test mock CRM tool"""
    async def run_test():
        # Try a few times due to simulated failures
        for _ in range(5):
            result = await MockCRM.get_customer("user_123")
            if result.success:
                assert result.data["name"] == "John Doe"
                break
        
        result = await MockCRM.get_customer("nonexistent")
        assert result.success is False
    
    event_loop.run_until_complete(run_test())

def test_mock_billing(db_setup, event_loop):
    """Test mock billing tools"""
    async def run_test():
        # Get subscription - retry if simulated failure
        for _ in range(5):
            result = await MockBilling.get_subscription("user_123")
            if result.success:
                assert result.data["plan"] == "pro"
                break
        
        # Get billing history
        for _ in range(5):
            result = await MockBilling.get_billing_history("user_123")
            if result.success:
                assert "history" in result.data
                break
    
    event_loop.run_until_complete(run_test())
