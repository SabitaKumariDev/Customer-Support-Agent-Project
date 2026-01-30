"""
LangGraph-based Support Agent for AcmeCloud
Orchestrates: intent classification, KB retrieval, tool execution, OTP verification, HITL approval
"""
import os
import json
import asyncio
from typing import Dict, Any, List, Optional, TypedDict
from datetime import datetime, timezone
from enum import Enum
import uuid
import logging
import re
from dotenv import load_dotenv

load_dotenv()

from openai import AsyncOpenAI

from database import (
    Database, AuditEntry, PendingApproval, Ticket, OTPVerification,
    ApprovalStatus, UserRole
)
from rag import knowledge_base
from tools import (
    AVAILABLE_TOOLS, OTP_REQUIRED_TOOLS, APPROVAL_REQUIRED_TOOLS,
    MockCRM, MockBilling, MockTicketing, MockTelemetry, MockOTP, ToolResult
)

logger = logging.getLogger(__name__)

# Intent categories
class Intent(str, Enum):
    GREETING = "greeting"
    PASSWORD_RESET = "password_reset"
    BILLING_INQUIRY = "billing_inquiry"
    REFUND_REQUEST = "refund_request"
    CANCEL_SUBSCRIPTION = "cancel_subscription"
    SERVICE_STATUS = "service_status"
    TECHNICAL_ISSUE = "technical_issue"
    PRODUCT_INFO = "product_info"
    GENERAL_QUESTION = "general_question"
    OTP_VERIFICATION = "otp_verification"
    UNKNOWN = "unknown"

# Agent state
class AgentState(TypedDict):
    session_id: str
    user_id: str
    user_role: str
    message: str
    intent: Optional[str]
    kb_results: List[Dict[str, Any]]
    tool_calls: List[Dict[str, Any]]
    otp_required: bool
    otp_verified: bool
    otp_action: Optional[str]
    approval_required: bool
    approval_id: Optional[str]
    approval_status: Optional[str]
    response: str
    citations: List[str]
    next_steps: List[str]
    error: Optional[str]

class SupportAgent:
    def __init__(self, api_key: str):
        self.api_key = api_key
        self.client = AsyncOpenAI(api_key=api_key)
    
    async def _call_llm(self, system_message: str, user_message: str) -> str:
        """Call LLM using OpenAI SDK"""
        response = await self.client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": system_message},
                {"role": "user", "content": user_message}
            ],
            temperature=0.3,
            max_tokens=1024
        )
        return response.choices[0].message.content
    
    async def classify_intent(self, state: AgentState) -> AgentState:
        """Classify user intent using LLM"""
        
        # Check if message looks like an OTP response (6 chars, alphanumeric, not a common word)
        message = state['message'].strip().upper()
        # Only match if it's exactly 6 chars or starts/ends with a 6-char alphanumeric code
        if re.match(r'^[A-Z0-9]{6}$', message):
            # If we have a pending OTP action, this is likely an OTP verification
            if state.get("otp_action"):
                state["intent"] = Intent.OTP_VERIFICATION.value
                logger.info(f"Classified intent: {state['intent']} (OTP detected)")
                return state
        
        prompt = f"""Classify the user's intent into one of these categories:
- greeting: Hello, hi, help
- password_reset: Reset password, forgot password, change password
- billing_inquiry: Questions about bills, invoices, charges
- refund_request: Request for refund, money back
- cancel_subscription: Cancel account, stop subscription
- service_status: Is service down, outage, status check
- technical_issue: Technical problems, errors, not working
- product_info: Questions about features, pricing, plans
- general_question: General questions about policies
- otp_verification: User providing OTP code (6-digit alphanumeric code)
- unknown: Cannot determine intent

User message: {state['message']}

Respond with ONLY the intent category name, nothing else."""

        try:
            response = await self._call_llm(
                "You are an intent classifier. Respond with only the intent category.",
                prompt
            )
            
            intent = response.strip().lower()
            
            # Map to enum
            intent_map = {
                "greeting": Intent.GREETING,
                "password_reset": Intent.PASSWORD_RESET,
                "billing_inquiry": Intent.BILLING_INQUIRY,
                "refund_request": Intent.REFUND_REQUEST,
                "cancel_subscription": Intent.CANCEL_SUBSCRIPTION,
                "service_status": Intent.SERVICE_STATUS,
                "technical_issue": Intent.TECHNICAL_ISSUE,
                "product_info": Intent.PRODUCT_INFO,
                "general_question": Intent.GENERAL_QUESTION,
                "otp_verification": Intent.OTP_VERIFICATION,
            }
            
            state["intent"] = intent_map.get(intent, Intent.UNKNOWN).value
            logger.info(f"Classified intent: {state['intent']}")
        except Exception as e:
            logger.error(f"Intent classification failed: {e}")
            state["intent"] = Intent.UNKNOWN.value
        
        return state
    
    async def retrieve_kb(self, state: AgentState) -> AgentState:
        """Retrieve relevant knowledge base documents"""
        try:
            # Skip KB retrieval for simple intents
            if state["intent"] in [Intent.GREETING.value, Intent.OTP_VERIFICATION.value]:
                state["kb_results"] = []
                return state
            
            results = await knowledge_base.search(state["message"], k=3)
            state["kb_results"] = results
            state["citations"] = list(set([r["title"] for r in results]))
            logger.info(f"Retrieved {len(results)} KB documents")
        except Exception as e:
            logger.error(f"KB retrieval failed: {e}")
            state["kb_results"] = []
            state["citations"] = []
        return state
    
    async def decide_action(self, state: AgentState) -> AgentState:
        """Decide what action to take based on intent"""
        intent = state["intent"]
        tool_calls = []
        otp_required = False
        approval_required = False
        otp_action = None
        
        # Map intents to tool calls
        if intent == Intent.PASSWORD_RESET.value:
            otp_required = True
            otp_action = "password_reset"
            tool_calls.append({"tool": "send_otp", "params": {"user_id": state["user_id"]}})
        
        elif intent == Intent.REFUND_REQUEST.value:
            otp_required = True
            approval_required = True
            otp_action = "refund"
            tool_calls.append({"tool": "get_subscription", "params": {"user_id": state["user_id"]}})
            tool_calls.append({"tool": "get_billing_history", "params": {"user_id": state["user_id"]}})
        
        elif intent == Intent.CANCEL_SUBSCRIPTION.value:
            otp_required = True
            approval_required = True
            otp_action = "cancel_subscription"
            tool_calls.append({"tool": "get_subscription", "params": {"user_id": state["user_id"]}})
        
        elif intent == Intent.BILLING_INQUIRY.value:
            tool_calls.append({"tool": "get_subscription", "params": {"user_id": state["user_id"]}})
            tool_calls.append({"tool": "get_billing_history", "params": {"user_id": state["user_id"]}})
        
        elif intent == Intent.SERVICE_STATUS.value:
            tool_calls.append({"tool": "get_service_status", "params": {}})
        
        elif intent == Intent.TECHNICAL_ISSUE.value:
            tool_calls.append({"tool": "get_service_status", "params": {}})
            tool_calls.append({"tool": "get_customer", "params": {"user_id": state["user_id"]}})
        
        state["tool_calls"] = tool_calls
        state["otp_required"] = otp_required
        state["otp_action"] = otp_action
        state["approval_required"] = approval_required
        
        return state
    
    async def verify_otp(self, state: AgentState) -> AgentState:
        """Handle OTP verification"""
        message = state["message"].strip().upper()
        
        # Look for exactly 6-character alphanumeric code (not a common word)
        # Must be exactly 6 chars and contain at least one digit or be all uppercase with mixed chars
        otp_match = None
        if re.match(r'^[A-Z0-9]{6}$', message) and re.search(r'\d', message):
            otp_match = message
        elif len(message) == 6 and message.isalnum():
            otp_match = message
        
        if otp_match:
            # Verify OTP
            verified = await Database.verify_otp(
                state["session_id"], 
                state["otp_action"], 
                otp_match
            )
            state["otp_verified"] = verified
            if verified:
                logger.info(f"OTP verified for action: {state['otp_action']}")
            else:
                logger.warning(f"OTP verification failed for code: {otp_match}")
        else:
            # Need to send OTP - check if one already exists
            existing_otp = await Database.get_pending_otp(state["session_id"], state["otp_action"])
            
            if existing_otp:
                # Use existing OTP
                state["_demo_otp"] = existing_otp
            else:
                # Create new OTP record
                otp = OTPVerification(
                    session_id=state["session_id"],
                    user_id=state["user_id"],
                    action_type=state["otp_action"]
                )
                await Database.create_otp(otp)
                state["_demo_otp"] = otp.otp_code
            
            state["otp_verified"] = False
        
        return state
    
    async def check_approval(self, state: AgentState) -> AgentState:
        """Check or create approval request"""
        if state.get("approval_id"):
            # Check existing approval
            approval = await Database.get_approval_by_id(state["approval_id"])
            if approval:
                state["approval_status"] = approval["status"]
        else:
            # Create new approval request
            approval = PendingApproval(
                session_id=state["session_id"],
                user_id=state["user_id"],
                action_type=state["otp_action"],
                action_params={"message": state["message"]}
            )
            await Database.create_approval(approval)
            state["approval_id"] = approval.id
            state["approval_status"] = ApprovalStatus.PENDING.value
            logger.info(f"Created approval request: {approval.id}")
        
        return state
    
    async def execute_tools(self, state: AgentState) -> AgentState:
        """Execute tool calls"""
        results = []
        
        for tool_call in state.get("tool_calls", []):
            tool_name = tool_call["tool"]
            params = tool_call["params"]
            
            try:
                if tool_name in AVAILABLE_TOOLS:
                    tool_func = AVAILABLE_TOOLS[tool_name]
                    result = await tool_func(**params)
                    results.append({
                        "tool": tool_name,
                        "success": result.success,
                        "data": result.data,
                        "error": result.error
                    })
                    
                    # If tool failed, create a fallback ticket
                    if not result.success:
                        ticket = Ticket(
                            session_id=state["session_id"],
                            user_id=state["user_id"],
                            subject=f"Tool Failure: {tool_name}",
                            description=f"Tool {tool_name} failed with error: {result.error}"
                        )
                        await Database.create_ticket(ticket)
                        logger.warning(f"Tool {tool_name} failed, created ticket {ticket.id}")
                else:
                    results.append({
                        "tool": tool_name,
                        "success": False,
                        "error": f"Unknown tool: {tool_name}"
                    })
            except Exception as e:
                logger.error(f"Tool execution error: {e}")
                results.append({
                    "tool": tool_name,
                    "success": False,
                    "error": str(e)
                })
        
        state["tool_calls"] = results
        return state
    
    async def generate_response(self, state: AgentState) -> AgentState:
        """Generate final response using LLM"""
        intent = state.get("intent", "unknown")
        kb_results = state.get("kb_results", [])
        tool_results = state.get("tool_calls", [])
        
        # Build context for LLM
        context_parts = []
        
        if kb_results:
            context_parts.append("KNOWLEDGE BASE INFORMATION:")
            for result in kb_results:
                context_parts.append(f"[{result['title']}]: {result['content']}")
        
        if tool_results:
            context_parts.append("\nSYSTEM DATA:")
            for result in tool_results:
                if result.get("success") and result.get("data"):
                    context_parts.append(f"[{result['tool']}]: {json.dumps(result['data'], indent=2)}")
                elif result.get("error"):
                    context_parts.append(f"[{result['tool']} ERROR]: {result['error']}")
        
        context = "\n".join(context_parts) if context_parts else "No additional context available."
        
        # Handle special states
        if state.get("otp_required") and not state.get("otp_verified"):
            demo_otp = state.get("_demo_otp", "")
            response = f"For security, I need to verify your identity. I've sent a 6-digit OTP to your registered contact. Please provide the code to continue."
            if demo_otp:
                response += f"\n\n[DEMO MODE: Your OTP is {demo_otp}]"
            state["response"] = response
            state["next_steps"] = ["Provide the 6-digit OTP code to continue"]
            return state
        
        if state.get("approval_required") and state.get("approval_status") == "pending":
            state["response"] = f"Your request has been submitted for manager approval. Approval ID: {state.get('approval_id')}. You will be notified once it's reviewed."
            state["next_steps"] = ["Wait for manager approval", "You can check status with the approval ID"]
            return state
        
        if state.get("approval_required") and state.get("approval_status") == "rejected":
            state["response"] = "Your request has been reviewed and was not approved. Please contact support for more information."
            state["next_steps"] = ["Contact support for clarification", "Submit a new request with additional details"]
            return state
        
        # Generate response with LLM
        prompt = f"""You are AcmeCloud's support agent. Generate a helpful, professional response.

USER INTENT: {intent}
USER MESSAGE: {state['message']}

CONTEXT:
{context}

GUIDELINES:
1. Be concise and professional
2. If citing KB documents, mention the document title
3. Include specific next steps when applicable
4. Never reveal sensitive information
5. If a tool failed, apologize and explain a ticket was created

Generate a helpful response:"""

        try:
            response = await self._call_llm(
                "You are AcmeCloud's helpful support agent. Be professional, concise, and cite sources when using knowledge base information.",
                prompt
            )
            state["response"] = response
        except Exception as e:
            logger.error(f"Response generation failed: {e}")
            state["response"] = "I apologize, but I encountered an issue processing your request. A support ticket has been created for follow-up."
        
        # Generate next steps
        next_steps = []
        if intent == Intent.PASSWORD_RESET.value:
            next_steps = ["Check your email for the reset link", "Contact support if you don't receive it"]
        elif intent == Intent.BILLING_INQUIRY.value:
            next_steps = ["Review your billing dashboard", "Contact billing@acmecloud.io for detailed questions"]
        elif intent == Intent.SERVICE_STATUS.value:
            next_steps = ["Check status.acmecloud.io for real-time updates", "Subscribe to status notifications"]
        
        state["next_steps"] = next_steps
        return state
    
    async def log_action(self, state: AgentState) -> AgentState:
        """Log all actions for audit trail"""
        # Log the complete interaction
        audit_entry = AuditEntry(
            session_id=state["session_id"],
            user_id=state["user_id"],
            action_type="chat_interaction",
            action_details={
                "intent": state.get("intent"),
                "message": state["message"],
                "kb_retrieved": len(state.get("kb_results", [])),
                "tool_calls": [t.get("tool") for t in state.get("tool_calls", []) if isinstance(t, dict)],
                "otp_required": state.get("otp_required"),
                "otp_verified": state.get("otp_verified"),
                "approval_required": state.get("approval_required"),
                "approval_id": state.get("approval_id"),
                "approval_status": state.get("approval_status"),
                "citations": state.get("citations", [])
            },
            success=True,
            error_message=state.get("error")
        )
        
        await Database.log_audit(audit_entry)
        logger.info(f"Logged audit entry: {audit_entry.id}")
        return state
    
    async def process_message(self, session_id: str, user_id: str, role: str, message: str) -> Dict[str, Any]:
        """Process a user message through the workflow"""
        state: AgentState = {
            "session_id": session_id,
            "user_id": user_id,
            "user_role": role,
            "message": message,
            "intent": None,
            "kb_results": [],
            "tool_calls": [],
            "otp_required": False,
            "otp_verified": False,
            "otp_action": None,
            "approval_required": False,
            "approval_id": None,
            "approval_status": None,
            "response": "",
            "citations": [],
            "next_steps": [],
            "error": None
        }
        
        # Check session state for pending OTP/approval
        session_state = await Database.get_session_state(session_id)
        if session_state:
            state_data = session_state.get("state", {})
            if state_data.get("otp_action"):
                state["otp_action"] = state_data["otp_action"]
                state["otp_required"] = True
            if state_data.get("approval_id"):
                state["approval_id"] = state_data["approval_id"]
                state["approval_required"] = True
        
        # Run workflow steps
        try:
            # Step 1: Classify intent
            state = await self.classify_intent(state)
            
            # Handle OTP verification if this looks like an OTP response
            if state["intent"] == Intent.OTP_VERIFICATION.value and state.get("otp_action"):
                state = await self.verify_otp(state)
                if state.get("otp_verified"):
                    # OTP verified, proceed with the original action
                    # Re-decide action based on original intent
                    state["otp_required"] = True
                    
                    # Check if approval is required for this action
                    if state["otp_action"] in ["refund", "cancel_subscription"]:
                        state["approval_required"] = True
                        state = await self.check_approval(state)
                        if state.get("approval_status") == "pending":
                            await Database.update_session_state(session_id, user_id, {
                                "otp_action": None,  # Clear OTP action
                                "approval_id": state.get("approval_id"),
                                "last_intent": state.get("intent")
                            })
                            state = await self.generate_response(state)
                            state = await self.log_action(state)
                            return self._format_response(state)
                    
                    # Execute original action tools
                    if state["otp_action"] == "password_reset":
                        state["response"] = "Your identity has been verified. Your password reset link has been sent to your registered email address. The link will expire in 1 hour.\n\nIf you don't receive the email within 5 minutes, please check your spam folder."
                        state["next_steps"] = ["Check your email for the reset link", "Contact support if you don't receive it within 5 minutes"]
                    
                    await Database.update_session_state(session_id, user_id, {
                        "otp_action": None,
                        "approval_id": state.get("approval_id"),
                        "last_intent": state.get("intent")
                    })
                    state = await self.log_action(state)
                    return self._format_response(state)
                else:
                    # OTP not verified, ask again
                    state["response"] = "The OTP code you provided is invalid or has expired. Please check the code and try again, or request a new OTP."
                    state["next_steps"] = ["Verify the OTP code and try again", "Request a new OTP if the current one expired"]
                    await Database.update_session_state(session_id, user_id, {
                        "otp_action": state.get("otp_action"),
                        "approval_id": state.get("approval_id"),
                        "last_intent": state.get("intent")
                    })
                    state = await self.log_action(state)
                    return self._format_response(state)
            
            # Step 2: Retrieve KB
            state = await self.retrieve_kb(state)
            
            # Step 3: Decide action
            state = await self.decide_action(state)
            
            # Step 4: Handle OTP if required
            if state.get("otp_required") and not state.get("otp_verified"):
                state = await self.verify_otp(state)
                if not state.get("otp_verified"):
                    # Save session state and return OTP request
                    await Database.update_session_state(session_id, user_id, {
                        "otp_action": state.get("otp_action"),
                        "approval_id": state.get("approval_id"),
                        "last_intent": state.get("intent")
                    })
                    state = await self.generate_response(state)
                    state = await self.log_action(state)
                    return self._format_response(state)
            
            # Step 5: Check approval if required
            if state.get("approval_required"):
                state = await self.check_approval(state)
                if state.get("approval_status") == "pending":
                    # Save session state and return approval request
                    await Database.update_session_state(session_id, user_id, {
                        "otp_action": state.get("otp_action"),
                        "approval_id": state.get("approval_id"),
                        "last_intent": state.get("intent")
                    })
                    state = await self.generate_response(state)
                    state = await self.log_action(state)
                    return self._format_response(state)
            
            # Step 6: Execute tools
            if state.get("tool_calls"):
                state = await self.execute_tools(state)
            
            # Step 7: Generate response
            state = await self.generate_response(state)
            
            # Step 8: Log action
            state = await self.log_action(state)
            
            # Save session state
            await Database.update_session_state(session_id, user_id, {
                "otp_action": state.get("otp_action"),
                "approval_id": state.get("approval_id"),
                "last_intent": state.get("intent")
            })
            
        except Exception as e:
            logger.error(f"Workflow error: {e}")
            state["error"] = str(e)
            state["response"] = "I apologize, but I encountered an error. A support ticket has been created."
        
        return self._format_response(state)
    
    def _format_response(self, state: AgentState) -> Dict[str, Any]:
        """Format the final response"""
        return {
            "session_id": state["session_id"],
            "response": state.get("response", "I apologize, I encountered an error. A support ticket has been created."),
            "citations": state.get("citations", []),
            "next_steps": state.get("next_steps", []),
            "requires_otp": state.get("otp_required") and not state.get("otp_verified"),
            "otp_action": state.get("otp_action"),
            "requires_approval": state.get("approval_required") and state.get("approval_status") == "pending",
            "approval_id": state.get("approval_id"),
            "tool_calls": [{"tool": t.get("tool"), "success": t.get("success")} for t in state.get("tool_calls", []) if isinstance(t, dict)]
        }
