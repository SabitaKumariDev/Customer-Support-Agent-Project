"""
Mocked external system tools for AcmeCloud Support Agent
"""
import random
import uuid
from datetime import datetime, timezone, timedelta
from typing import Dict, Any, Optional
from pydantic import BaseModel
import logging

logger = logging.getLogger(__name__)

# Simulated failure rate for tool calls
TOOL_FAILURE_RATE = 0.1  # 10% chance of failure

def should_fail() -> bool:
    """Determine if a tool call should fail (for testing reliability)"""
    return random.random() < TOOL_FAILURE_RATE

class ToolResult(BaseModel):
    success: bool
    data: Optional[Dict[str, Any]] = None
    error: Optional[str] = None

# Mock CRM Data
MOCK_CUSTOMERS = {
    "user_123": {
        "id": "user_123",
        "name": "John Doe",
        "email": "john.doe@example.com",
        "phone": "+1-555-0123",
        "plan": "pro",
        "created_at": "2024-01-15",
        "account_status": "active"
    },
    "user_456": {
        "id": "user_456",
        "name": "Jane Smith",
        "email": "jane.smith@example.com",
        "phone": "+1-555-0456",
        "plan": "enterprise",
        "created_at": "2023-06-20",
        "account_status": "active"
    }
}

# Mock Subscription Data
MOCK_SUBSCRIPTIONS = {
    "user_123": {
        "subscription_id": "sub_abc123",
        "plan": "pro",
        "status": "active",
        "billing_cycle": "monthly",
        "amount": 49.99,
        "next_billing_date": (datetime.now(timezone.utc) + timedelta(days=15)).isoformat(),
        "started_at": "2024-01-15"
    },
    "user_456": {
        "subscription_id": "sub_xyz789",
        "plan": "enterprise",
        "status": "active",
        "billing_cycle": "annual",
        "amount": 4999.00,
        "next_billing_date": (datetime.now(timezone.utc) + timedelta(days=180)).isoformat(),
        "started_at": "2023-06-20"
    }
}

# Mock Billing History
MOCK_BILLING_HISTORY = {
    "user_123": [
        {"date": "2024-11-15", "amount": 49.99, "status": "paid", "invoice_id": "inv_001"},
        {"date": "2024-10-15", "amount": 49.99, "status": "paid", "invoice_id": "inv_002"},
        {"date": "2024-09-15", "amount": 49.99, "status": "paid", "invoice_id": "inv_003"},
    ],
    "user_456": [
        {"date": "2024-06-20", "amount": 4999.00, "status": "paid", "invoice_id": "inv_100"},
    ]
}

# Mock Telemetry Data
MOCK_TELEMETRY = {
    "compute": {"status": "operational", "latency_ms": 45, "error_rate": 0.01},
    "storage": {"status": "operational", "latency_ms": 32, "error_rate": 0.001},
    "database": {"status": "degraded", "latency_ms": 150, "error_rate": 0.05},
    "api_gateway": {"status": "operational", "latency_ms": 25, "error_rate": 0.002},
}

class MockCRM:
    """Mocked CRM system"""
    
    @staticmethod
    async def get_customer(user_id: str) -> ToolResult:
        """Get customer information from CRM"""
        if should_fail():
            logger.warning(f"CRM get_customer failed (simulated failure)")
            return ToolResult(success=False, error="CRM service temporarily unavailable")
        
        customer = MOCK_CUSTOMERS.get(user_id)
        if customer:
            return ToolResult(success=True, data=customer)
        return ToolResult(success=False, error=f"Customer {user_id} not found")
    
    @staticmethod
    async def update_customer(user_id: str, updates: Dict[str, Any]) -> ToolResult:
        """Update customer information"""
        if should_fail():
            return ToolResult(success=False, error="CRM service temporarily unavailable")
        
        if user_id in MOCK_CUSTOMERS:
            # In real system, this would update the database
            return ToolResult(success=True, data={"updated": True, "user_id": user_id})
        return ToolResult(success=False, error=f"Customer {user_id} not found")

class MockBilling:
    """Mocked Billing/Subscription system"""
    
    @staticmethod
    async def get_subscription(user_id: str) -> ToolResult:
        """Get subscription details"""
        if should_fail():
            return ToolResult(success=False, error="Billing service temporarily unavailable")
        
        subscription = MOCK_SUBSCRIPTIONS.get(user_id)
        if subscription:
            return ToolResult(success=True, data=subscription)
        return ToolResult(success=False, error=f"Subscription for {user_id} not found")
    
    @staticmethod
    async def get_billing_history(user_id: str) -> ToolResult:
        """Get billing history"""
        if should_fail():
            return ToolResult(success=False, error="Billing service temporarily unavailable")
        
        history = MOCK_BILLING_HISTORY.get(user_id, [])
        return ToolResult(success=True, data={"history": history})
    
    @staticmethod
    async def process_refund(user_id: str, amount: float, reason: str) -> ToolResult:
        """Process a refund"""
        if should_fail():
            return ToolResult(success=False, error="Refund processing failed - payment gateway error")
        
        refund_id = f"ref_{uuid.uuid4().hex[:8]}"
        return ToolResult(success=True, data={
            "refund_id": refund_id,
            "user_id": user_id,
            "amount": amount,
            "status": "processed",
            "reason": reason,
            "processed_at": datetime.now(timezone.utc).isoformat()
        })
    
    @staticmethod
    async def cancel_subscription(user_id: str, reason: str) -> ToolResult:
        """Cancel a subscription"""
        if should_fail():
            return ToolResult(success=False, error="Subscription cancellation failed - service error")
        
        if user_id not in MOCK_SUBSCRIPTIONS:
            return ToolResult(success=False, error=f"No active subscription for {user_id}")
        
        return ToolResult(success=True, data={
            "user_id": user_id,
            "status": "cancelled",
            "effective_date": (datetime.now(timezone.utc) + timedelta(days=30)).isoformat(),
            "reason": reason,
            "cancelled_at": datetime.now(timezone.utc).isoformat()
        })

class MockTicketing:
    """Mocked Ticketing system"""
    
    @staticmethod
    async def create_ticket(user_id: str, subject: str, description: str, priority: str = "medium") -> ToolResult:
        """Create a support ticket"""
        if should_fail():
            return ToolResult(success=False, error="Ticketing system temporarily unavailable")
        
        ticket_id = f"TKT-{uuid.uuid4().hex[:6].upper()}"
        return ToolResult(success=True, data={
            "ticket_id": ticket_id,
            "user_id": user_id,
            "subject": subject,
            "description": description,
            "priority": priority,
            "status": "open",
            "created_at": datetime.now(timezone.utc).isoformat()
        })
    
    @staticmethod
    async def get_tickets(user_id: str) -> ToolResult:
        """Get user's tickets"""
        if should_fail():
            return ToolResult(success=False, error="Ticketing system temporarily unavailable")
        
        # Return empty list for mock
        return ToolResult(success=True, data={"tickets": []})

class MockTelemetry:
    """Mocked Telemetry system (read-only)"""
    
    @staticmethod
    async def get_service_status() -> ToolResult:
        """Get current service status"""
        if should_fail():
            return ToolResult(success=False, error="Telemetry service temporarily unavailable")
        
        return ToolResult(success=True, data=MOCK_TELEMETRY)
    
    @staticmethod
    async def get_service_health(service: str) -> ToolResult:
        """Get health of a specific service"""
        if should_fail():
            return ToolResult(success=False, error="Telemetry service temporarily unavailable")
        
        if service in MOCK_TELEMETRY:
            return ToolResult(success=True, data={service: MOCK_TELEMETRY[service]})
        return ToolResult(success=False, error=f"Unknown service: {service}")

class MockOTP:
    """Mocked OTP service"""
    
    @staticmethod
    async def send_otp(user_id: str, channel: str = "sms") -> ToolResult:
        """Send OTP to user"""
        if should_fail():
            return ToolResult(success=False, error="OTP service temporarily unavailable")
        
        # Generate a mock OTP (in production, this would be sent via SMS/email)
        otp_code = str(random.randint(100000, 999999))
        return ToolResult(success=True, data={
            "otp_sent": True,
            "channel": channel,
            "expires_in_seconds": 300,
            # For demo purposes, we include the OTP in response
            # In production, this would NEVER be returned
            "_demo_otp": otp_code
        })

# Tool registry for agent
AVAILABLE_TOOLS = {
    "get_customer": MockCRM.get_customer,
    "update_customer": MockCRM.update_customer,
    "get_subscription": MockBilling.get_subscription,
    "get_billing_history": MockBilling.get_billing_history,
    "process_refund": MockBilling.process_refund,
    "cancel_subscription": MockBilling.cancel_subscription,
    "create_ticket": MockTicketing.create_ticket,
    "get_tickets": MockTicketing.get_tickets,
    "get_service_status": MockTelemetry.get_service_status,
    "get_service_health": MockTelemetry.get_service_health,
    "send_otp": MockOTP.send_otp,
}

# Tools requiring OTP verification
OTP_REQUIRED_TOOLS = {"process_refund", "cancel_subscription", "update_customer"}

# Tools requiring manager approval (HITL)
APPROVAL_REQUIRED_TOOLS = {"process_refund", "cancel_subscription"}
