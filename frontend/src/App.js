import { useState, useRef, useEffect, useCallback } from "react";
import "@/App.css";
import { BrowserRouter, Routes, Route, NavLink } from "react-router-dom";
import axios from "axios";
import { Toaster, toast } from "sonner";
import { 
  Terminal, MessageSquare, ShieldAlert, Activity, 
  Send, CheckCircle2, XCircle, Clock, AlertTriangle,
  ChevronRight, User, Bot, Loader2, FileText, X
} from "lucide-react";
import { Button } from "./components/ui/button";
import { Input } from "./components/ui/input";
import { ScrollArea } from "./components/ui/scroll-area";
import { Badge } from "./components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "./components/ui/card";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "./components/ui/tabs";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "./components/ui/dialog";

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;
const API = `${BACKEND_URL}/api`;

// Document Viewer Modal Component
const DocumentViewer = ({ isOpen, onClose, documentTitle }) => {
  const [content, setContent] = useState("");
  const [isLoading, setIsLoading] = useState(false);

  useEffect(() => {
    if (isOpen && documentTitle) {
      setIsLoading(true);
      axios.get(`${API}/kb/documents/${encodeURIComponent(documentTitle)}`)
        .then(response => {
          setContent(response.data.content);
        })
        .catch(error => {
          console.error("Failed to load document:", error);
          toast.error("Failed to load document");
          setContent("Failed to load document content.");
        })
        .finally(() => {
          setIsLoading(false);
        });
    }
  }, [isOpen, documentTitle]);

  // Simple markdown to HTML converter
  const renderMarkdown = (text) => {
    if (!text) return "";
    
    // Convert markdown to basic HTML
    let html = text
      // Headers
      .replace(/^### (.*$)/gim, '<h3 class="text-lg font-semibold text-white mt-4 mb-2">$1</h3>')
      .replace(/^## (.*$)/gim, '<h2 class="text-xl font-bold text-white mt-6 mb-3">$1</h2>')
      .replace(/^# (.*$)/gim, '<h1 class="text-2xl font-bold text-white mt-6 mb-4">$1</h1>')
      // Bold
      .replace(/\*\*(.*?)\*\*/g, '<strong class="text-white font-semibold">$1</strong>')
      // Italic
      .replace(/\*(.*?)\*/g, '<em>$1</em>')
      // Code blocks
      .replace(/```([\s\S]*?)```/g, '<pre class="bg-zinc-950 p-3 rounded-sm overflow-x-auto my-2 text-xs"><code>$1</code></pre>')
      // Inline code
      .replace(/`(.*?)`/g, '<code class="bg-zinc-950 px-1 rounded text-blue-400">$1</code>')
      // Tables (basic)
      .replace(/\|(.*)\|/g, (match) => {
        const cells = match.split('|').filter(c => c.trim());
        if (cells.some(c => c.trim().match(/^[-:]+$/))) {
          return ''; // Skip separator row
        }
        return `<tr class="border-b border-zinc-700">${cells.map(c => `<td class="px-3 py-2 text-sm">${c.trim()}</td>`).join('')}</tr>`;
      })
      // Lists
      .replace(/^- (.*$)/gim, '<li class="ml-4 list-disc text-zinc-300">$1</li>')
      .replace(/^\d+\. (.*$)/gim, '<li class="ml-4 list-decimal text-zinc-300">$1</li>')
      // Paragraphs
      .replace(/\n\n/g, '</p><p class="my-3 text-zinc-300">')
      // Line breaks
      .replace(/\n/g, '<br />');
    
    return `<p class="text-zinc-300">${html}</p>`;
  };

  return (
    <Dialog open={isOpen} onOpenChange={onClose}>
      <DialogContent className="max-w-3xl max-h-[80vh] bg-zinc-900 border-zinc-700">
        <DialogHeader>
          <DialogTitle className="font-mono text-xl text-white flex items-center gap-2">
            <FileText className="w-5 h-5 text-blue-500" />
            {documentTitle}
          </DialogTitle>
          <DialogDescription className="text-zinc-400">
            Knowledge Base Document
          </DialogDescription>
        </DialogHeader>
        <ScrollArea className="h-[60vh] pr-4">
          {isLoading ? (
            <div className="flex items-center justify-center py-12">
              <Loader2 className="w-6 h-6 animate-spin text-blue-500" />
            </div>
          ) : (
            <div 
              className="prose prose-invert prose-sm max-w-none"
              dangerouslySetInnerHTML={{ __html: renderMarkdown(content) }}
            />
          )}
        </ScrollArea>
      </DialogContent>
    </Dialog>
  );
};

// Chat Page Component
const ChatPage = () => {
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const [sessionId] = useState(() => `session-${Date.now()}`);
  const [userId] = useState("user_123");
  const scrollRef = useRef(null);
  
  // Document viewer state
  const [docViewerOpen, setDocViewerOpen] = useState(false);
  const [selectedDoc, setSelectedDoc] = useState("");

  const openDocument = (title) => {
    setSelectedDoc(title);
    setDocViewerOpen(true);
  };

  const scrollToBottom = useCallback(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, []);

  useEffect(() => {
    scrollToBottom();
  }, [messages, scrollToBottom]);

  const sendMessage = async (e) => {
    e.preventDefault();
    if (!input.trim() || isLoading) return;

    const userMessage = input.trim();
    setInput("");
    setMessages(prev => [...prev, { role: "user", content: userMessage }]);
    setIsLoading(true);

    try {
      const response = await axios.post(`${API}/chat`, {
        session_id: sessionId,
        user_id: userId,
        role: "end_user",
        message: userMessage
      });

      const data = response.data;
      setMessages(prev => [...prev, {
        role: "assistant",
        content: data.response,
        citations: data.citations || [],
        nextSteps: data.next_steps || [],
        requiresOtp: data.requires_otp,
        requiresApproval: data.requires_approval,
        approvalId: data.approval_id,
        toolCalls: data.tool_calls || []
      }]);
    } catch (error) {
      console.error("Chat error:", error);
      toast.error("Failed to send message. Please try again.");
      setMessages(prev => [...prev, {
        role: "assistant",
        content: "I apologize, but I encountered an error. Please try again.",
        isError: true
      }]);
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="flex h-[calc(100vh-4rem)] overflow-hidden" data-testid="chat-page">
      {/* Document Viewer Modal */}
      <DocumentViewer 
        isOpen={docViewerOpen} 
        onClose={() => setDocViewerOpen(false)} 
        documentTitle={selectedDoc}
      />
      
      {/* Chat Stream */}
      <div className="flex-1 flex flex-col border-r border-zinc-800">
        {/* Chat Header */}
        <div className="h-14 px-6 flex items-center border-b border-zinc-800 bg-zinc-900/50">
          <Bot className="w-5 h-5 text-blue-500 mr-2" />
          <span className="font-mono text-sm">AcmeCloud Support Agent</span>
          <Badge variant="outline" className="ml-3 badge-success text-[10px]">ONLINE</Badge>
        </div>

        {/* Messages */}
        <ScrollArea className="flex-1 p-6" ref={scrollRef}>
          <div className="space-y-6 max-w-3xl mx-auto">
            {messages.length === 0 && (
              <div className="text-center py-16">
                <Terminal className="w-12 h-12 text-zinc-600 mx-auto mb-4" />
                <h3 className="text-lg font-mono text-zinc-400">Welcome to AcmeCloud Support</h3>
                <p className="text-sm text-zinc-500 mt-2">
                  Ask about billing, account changes, or service status.
                </p>
              </div>
            )}
            
            {messages.map((msg, idx) => (
              <div
                key={idx}
                className={`flex gap-4 animate-slide-in ${msg.role === "user" ? "justify-end" : "justify-start"}`}
              >
                {msg.role !== "user" && (
                  <div className="w-8 h-8 rounded-sm bg-blue-600 flex items-center justify-center flex-shrink-0">
                    <Bot className="w-4 h-4 text-white" />
                  </div>
                )}
                
                <div className={`max-w-[80%] ${msg.role === "user" ? "order-first" : ""}`}>
                  <div className={`rounded-sm p-4 ${
                    msg.role === "user" 
                      ? "bg-blue-600 text-white" 
                      : msg.isError 
                        ? "bg-rose-900/30 border border-rose-500/30" 
                        : "bg-zinc-800 border border-zinc-700"
                  }`}>
                    <p className="text-sm whitespace-pre-wrap">{msg.content}</p>
                  </div>
                  
                  {/* Citations - Now Clickable */}
                  {msg.citations && msg.citations.length > 0 && (
                    <div className="mt-2 flex flex-wrap gap-2">
                      {msg.citations.map((cite, i) => (
                        <Badge 
                          key={i} 
                          variant="outline" 
                          className="badge-info text-[10px] cursor-pointer hover:bg-blue-500/25 transition-colors"
                          onClick={() => openDocument(cite)}
                          data-testid={`citation-${i}`}
                        >
                          <FileText className="w-3 h-3 mr-1" />
                          {cite}
                        </Badge>
                      ))}
                    </div>
                  )}
                  
                  {/* Tool Calls */}
                  {msg.toolCalls && msg.toolCalls.length > 0 && (
                    <div className="mt-2 flex flex-wrap gap-2">
                      {msg.toolCalls.map((tool, i) => (
                        <Badge 
                          key={i} 
                          variant="outline" 
                          className={tool.success ? "badge-success" : "badge-error"}
                        >
                          {tool.success ? <CheckCircle2 className="w-3 h-3 mr-1" /> : <XCircle className="w-3 h-3 mr-1" />}
                          {tool.tool}
                        </Badge>
                      ))}
                    </div>
                  )}
                  
                  {/* Next Steps */}
                  {msg.nextSteps && msg.nextSteps.length > 0 && (
                    <div className="mt-3 p-3 bg-zinc-900 rounded-sm border border-zinc-800">
                      <span className="text-[10px] uppercase tracking-wider font-mono text-zinc-500">Next Steps</span>
                      <ul className="mt-2 space-y-1">
                        {msg.nextSteps.map((step, i) => (
                          <li key={i} className="flex items-start gap-2 text-xs text-zinc-400">
                            <ChevronRight className="w-3 h-3 mt-0.5 text-blue-500" />
                            {step}
                          </li>
                        ))}
                      </ul>
                    </div>
                  )}
                  
                  {/* Approval Required */}
                  {msg.requiresApproval && msg.approvalId && (
                    <div className="mt-3 p-3 bg-amber-900/20 rounded-sm border border-amber-500/30">
                      <span className="text-[10px] uppercase tracking-wider font-mono text-amber-400">
                        Manager Approval Required
                      </span>
                      <p className="text-xs text-zinc-400 mt-1">
                        Approval ID: <code className="text-amber-400">{msg.approvalId}</code>
                      </p>
                    </div>
                  )}
                </div>
                
                {msg.role === "user" && (
                  <div className="w-8 h-8 rounded-sm bg-zinc-700 flex items-center justify-center flex-shrink-0">
                    <User className="w-4 h-4 text-zinc-300" />
                  </div>
                )}
              </div>
            ))}
            
            {isLoading && (
              <div className="flex gap-4 animate-slide-in">
                <div className="w-8 h-8 rounded-sm bg-blue-600 flex items-center justify-center">
                  <Bot className="w-4 h-4 text-white" />
                </div>
                <div className="bg-zinc-800 border border-zinc-700 rounded-sm p-4">
                  <div className="flex items-center gap-2">
                    <Loader2 className="w-4 h-4 animate-spin text-blue-500" />
                    <span className="text-sm text-zinc-400">Processing...</span>
                  </div>
                </div>
              </div>
            )}
          </div>
        </ScrollArea>

        {/* Input */}
        <div className="p-4 border-t border-zinc-800 bg-zinc-900/50">
          <form onSubmit={sendMessage} className="flex gap-3 max-w-3xl mx-auto">
            <Input
              data-testid="chat-input"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Type your message..."
              className="flex-1 bg-zinc-950 border-zinc-800 focus:border-blue-500 font-mono text-sm"
              disabled={isLoading}
            />
            <Button 
              data-testid="send-button"
              type="submit" 
              disabled={isLoading || !input.trim()}
              className="bg-blue-600 hover:bg-blue-500 glow-blue"
            >
              <Send className="w-4 h-4" />
            </Button>
          </form>
        </div>
      </div>

      {/* Side Panel */}
      <div className="w-80 bg-zinc-900/50 hidden lg:block">
        <div className="p-6">
          <h3 className="font-mono text-sm text-zinc-400 mb-4">Session Info</h3>
          <div className="space-y-3">
            <div className="p-3 bg-zinc-800 rounded-sm border border-zinc-700">
              <span className="text-[10px] uppercase tracking-wider font-mono text-zinc-500">Session ID</span>
              <p className="text-xs text-zinc-300 mt-1 font-mono truncate">{sessionId}</p>
            </div>
            <div className="p-3 bg-zinc-800 rounded-sm border border-zinc-700">
              <span className="text-[10px] uppercase tracking-wider font-mono text-zinc-500">User ID</span>
              <p className="text-xs text-zinc-300 mt-1 font-mono">{userId}</p>
            </div>
            <div className="p-3 bg-zinc-800 rounded-sm border border-zinc-700">
              <span className="text-[10px] uppercase tracking-wider font-mono text-zinc-500">Messages</span>
              <p className="text-xs text-zinc-300 mt-1 font-mono">{messages.length}</p>
            </div>
          </div>
          
          <h3 className="font-mono text-sm text-zinc-400 mt-6 mb-4">Quick Actions</h3>
          <div className="space-y-2">
            {["Check service status", "View my subscription", "Request a refund"].map((action, i) => (
              <Button
                key={i}
                variant="outline"
                size="sm"
                className="w-full justify-start text-xs border-zinc-700 hover:bg-zinc-800"
                onClick={() => setInput(action)}
              >
                <ChevronRight className="w-3 h-3 mr-2" />
                {action}
              </Button>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
};

// Manager Approvals Page
const ApprovalsPage = () => {
  const [approvals, setApprovals] = useState([]);
  const [isLoading, setIsLoading] = useState(true);

  const fetchApprovals = useCallback(async () => {
    try {
      const response = await axios.get(`${API}/approvals`);
      setApprovals(response.data.approvals || []);
    } catch (error) {
      console.error("Failed to fetch approvals:", error);
      toast.error("Failed to load approvals");
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchApprovals();
    const interval = setInterval(fetchApprovals, 10000);
    return () => clearInterval(interval);
  }, [fetchApprovals]);

  const handleApproval = async (approvalId, approve) => {
    try {
      await axios.post(`${API}/approve`, {
        approval_id: approvalId,
        manager_id: "manager_001",
        approve,
        reason: approve ? "Approved by manager" : "Rejected by manager"
      });
      toast.success(approve ? "Request approved" : "Request rejected");
      fetchApprovals();
    } catch (error) {
      console.error("Approval error:", error);
      toast.error("Failed to process approval");
    }
  };

  return (
    <div className="p-6" data-testid="approvals-page">
      <div className="max-w-4xl mx-auto">
        <div className="flex items-center justify-between mb-6">
          <div>
            <h1 className="text-2xl font-mono font-bold">Manager Approvals</h1>
            <p className="text-sm text-zinc-500 mt-1">Review and approve high-risk actions</p>
          </div>
          <Badge className={approvals.length > 0 ? "badge-warning" : "badge-success"}>
            {approvals.length} Pending
          </Badge>
        </div>

        {isLoading ? (
          <div className="flex items-center justify-center py-12">
            <Loader2 className="w-6 h-6 animate-spin text-blue-500" />
          </div>
        ) : approvals.length === 0 ? (
          <Card className="bg-zinc-900/50 border-zinc-800">
            <CardContent className="py-12 text-center">
              <CheckCircle2 className="w-12 h-12 text-emerald-500 mx-auto mb-4" />
              <p className="text-zinc-400">No pending approvals</p>
            </CardContent>
          </Card>
        ) : (
          <div className="space-y-4">
            {approvals.map((approval) => (
              <Card 
                key={approval.id} 
                className="bg-zinc-900/50 border-amber-500/30"
                data-testid={`approval-card-${approval.id}`}
              >
                <CardHeader className="pb-3">
                  <div className="flex items-start justify-between">
                    <div>
                      <CardTitle className="font-mono text-base flex items-center gap-2">
                        <AlertTriangle className="w-4 h-4 text-amber-500" />
                        {approval.action_type === "refund" ? "Refund Request" : "Subscription Cancellation"}
                      </CardTitle>
                      <CardDescription className="mt-1">
                        User: {approval.user_id} • Session: {approval.session_id.slice(0, 8)}...
                      </CardDescription>
                    </div>
                    <Badge className="badge-warning">
                      <Clock className="w-3 h-3 mr-1" />
                      Pending
                    </Badge>
                  </div>
                </CardHeader>
                <CardContent>
                  <div className="p-3 bg-zinc-950 rounded-sm border border-zinc-800 mb-4">
                    <span className="text-[10px] uppercase tracking-wider font-mono text-zinc-500">Approval ID</span>
                    <p className="text-xs text-zinc-300 mt-1 font-mono">{approval.id}</p>
                  </div>
                  <div className="flex gap-3">
                    <Button
                      data-testid={`approve-btn-${approval.id}`}
                      onClick={() => handleApproval(approval.id, true)}
                      className="flex-1 bg-emerald-600 hover:bg-emerald-500"
                    >
                      <CheckCircle2 className="w-4 h-4 mr-2" />
                      Approve
                    </Button>
                    <Button
                      data-testid={`reject-btn-${approval.id}`}
                      onClick={() => handleApproval(approval.id, false)}
                      variant="destructive"
                      className="flex-1"
                    >
                      <XCircle className="w-4 h-4 mr-2" />
                      Reject
                    </Button>
                  </div>
                </CardContent>
              </Card>
            ))}
          </div>
        )}
      </div>
    </div>
  );
};

// Audit Log Page
const AuditPage = () => {
  const [logs, setLogs] = useState([]);
  const [isLoading, setIsLoading] = useState(true);

  useEffect(() => {
    const fetchLogs = async () => {
      try {
        const response = await axios.get(`${API}/audit?limit=50`);
        setLogs(response.data.audit_log || []);
      } catch (error) {
        console.error("Failed to fetch audit logs:", error);
        toast.error("Failed to load audit logs");
      } finally {
        setIsLoading(false);
      }
    };
    fetchLogs();
  }, []);

  const getActionIcon = (actionType) => {
    switch (actionType) {
      case "chat_interaction":
        return <MessageSquare className="w-4 h-4 text-blue-500" />;
      case "approval_decision":
        return <ShieldAlert className="w-4 h-4 text-amber-500" />;
      case "otp_verification":
        return <CheckCircle2 className="w-4 h-4 text-emerald-500" />;
      default:
        return <Activity className="w-4 h-4 text-zinc-500" />;
    }
  };

  return (
    <div className="p-6" data-testid="audit-page">
      <div className="max-w-5xl mx-auto">
        <div className="mb-6">
          <h1 className="text-2xl font-mono font-bold">Audit Log</h1>
          <p className="text-sm text-zinc-500 mt-1">Complete history of all agent actions</p>
        </div>

        <Card className="bg-zinc-900/50 border-zinc-800">
          <CardContent className="p-0">
            {isLoading ? (
              <div className="flex items-center justify-center py-12">
                <Loader2 className="w-6 h-6 animate-spin text-blue-500" />
              </div>
            ) : logs.length === 0 ? (
              <div className="py-12 text-center">
                <Activity className="w-12 h-12 text-zinc-600 mx-auto mb-4" />
                <p className="text-zinc-400">No audit logs yet</p>
              </div>
            ) : (
              <div className="divide-y divide-zinc-800">
                {logs.map((log, idx) => (
                  <div key={idx} className="p-4 hover:bg-zinc-800/50 transition-colors">
                    <div className="flex items-start gap-4">
                      <div className="w-8 h-8 rounded-sm bg-zinc-800 flex items-center justify-center flex-shrink-0">
                        {getActionIcon(log.action_type)}
                      </div>
                      <div className="flex-1 min-w-0">
                        <div className="flex items-center gap-2 mb-1">
                          <span className="font-mono text-sm">{log.action_type}</span>
                          <Badge 
                            variant="outline" 
                            className={log.success ? "badge-success" : "badge-error"}
                          >
                            {log.success ? "Success" : "Failed"}
                          </Badge>
                        </div>
                        <p className="text-xs text-zinc-500">
                          User: {log.user_id} • Session: {log.session_id.slice(0, 8)}...
                        </p>
                        <p className="text-xs text-zinc-600 mt-1">
                          {new Date(log.timestamp).toLocaleString()}
                        </p>
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
};

// Navigation Header
const Header = () => {
  return (
    <header className="h-14 border-b border-zinc-800 bg-zinc-900/50 backdrop-blur-md sticky top-0 z-50">
      <div className="h-full px-6 flex items-center justify-between">
        <div className="flex items-center gap-2">
          <Terminal className="w-5 h-5 text-blue-500" />
          <span className="font-mono font-bold">AcmeCloud</span>
          <Badge variant="outline" className="ml-2 text-[10px] border-zinc-700">Support Agent</Badge>
        </div>
        
        <nav className="flex items-center gap-1">
          <NavLink to="/" end>
            {({ isActive }) => (
              <Button 
                variant={isActive ? "secondary" : "ghost"} 
                size="sm" 
                className="font-mono text-xs"
                data-testid="nav-chat"
              >
                <MessageSquare className="w-4 h-4 mr-2" />
                Chat
              </Button>
            )}
          </NavLink>
          <NavLink to="/approvals">
            {({ isActive }) => (
              <Button 
                variant={isActive ? "secondary" : "ghost"} 
                size="sm" 
                className="font-mono text-xs"
                data-testid="nav-approvals"
              >
                <ShieldAlert className="w-4 h-4 mr-2" />
                Approvals
              </Button>
            )}
          </NavLink>
          <NavLink to="/audit">
            {({ isActive }) => (
              <Button 
                variant={isActive ? "secondary" : "ghost"} 
                size="sm" 
                className="font-mono text-xs"
                data-testid="nav-audit"
              >
                <Activity className="w-4 h-4 mr-2" />
                Audit
              </Button>
            )}
          </NavLink>
        </nav>
      </div>
    </header>
  );
};

// Main App Component
function App() {
  return (
    <div className="min-h-screen bg-zinc-950">
      <BrowserRouter>
        <Header />
        <main className="h-[calc(100vh-3.5rem)]">
          <Routes>
            <Route path="/" element={<ChatPage />} />
            <Route path="/approvals" element={<ApprovalsPage />} />
            <Route path="/audit" element={<AuditPage />} />
          </Routes>
        </main>
        <Toaster 
          position="bottom-right" 
          toastOptions={{
            style: {
              background: "#18181b",
              border: "1px solid #27272a",
              color: "#fafafa"
            }
          }}
        />
      </BrowserRouter>
    </div>
  );
}

export default App;
