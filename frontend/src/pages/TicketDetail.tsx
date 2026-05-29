import { useState, useEffect } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import apiClient from '../api/client';
import { useAuth } from '../context/AuthContext';
interface AISuggestion {
  id: string;
  category: string;
  priority: string;
  reply_text: string;
}

interface AgentResponse {
  id: string;
  response_text: string;
  action: string;
  category: string;
  priority: string;
}

interface Ticket {
  id: string;
  subject: string;
  description: string;
  status: string;
  category: string | null;
  priority: string | null;
  created_at: string;
  ai_suggestion: AISuggestion | null;
  agent_response: AgentResponse | null;
}

export default function TicketDetail() {
  const { id } = useParams();
  const navigate = useNavigate();
  const { user } = useAuth();
  const [ticket, setTicket] = useState<Ticket | null>(null);
  const [responseText, setResponseText] = useState('');
  const [action, setAction] = useState<'accepted' | 'edited' | 'overridden'>('accepted');
  const [cat, setCat] = useState('bug');
  const [pri, setPri] = useState('medium');
  const [error, setError] = useState('');

  const isAgent = user?.role === 'agent' || user?.role === 'admin';

  useEffect(() => {
    apiClient.get(`/tickets/${id}/`).then(({ data }) => {
      setTicket(data);
      if (data.ai_suggestion) {
        setResponseText(data.ai_suggestion.reply_text);
        setCat(data.ai_suggestion.category);
        setPri(data.ai_suggestion.priority);
      }
    }).catch(() => navigate('/tickets'));
  }, [id, navigate]);

  const handleResponse = async () => {
    try {
      await apiClient.post(`/tickets/${id}/response/`, {
        response_text: responseText,
        action,
        category: cat,
        priority: pri,
      });
      window.location.reload();
    } catch (err: any) {
      setError(err.response?.data?.error || 'Failed to submit response');
    }
  };

  const handleStatusChange = async (status: string) => {
    try {
      await apiClient.patch(`/tickets/${id}/status/`, { status });
      window.location.reload();
    } catch (err: any) {
      setError(err.response?.data?.error || 'Failed to update status');
    }
  };

  if (!ticket) return <div className="p-6">Loading...</div>;

  return (
    <div className="max-w-3xl mx-auto mt-10 p-6">
      <button onClick={() => navigate('/tickets')} className="text-blue-500 mb-4">&larr; Back</button>

      <h1 className="text-2xl font-bold mb-2">{ticket.subject}</h1>
      <p className="text-gray-500 mb-4">Status: {ticket.status}</p>

      <div className="mb-4">
        <h2 className="font-bold">Description</h2>
        <p className="whitespace-pre-wrap">{ticket.description}</p>
      </div>

      {ticket.category && <p>Category: {ticket.category}</p>}
      {ticket.priority && <p>Priority: {ticket.priority}</p>}

      {ticket.ai_suggestion && (
        <div className="mt-4 p-4 bg-blue-50 rounded">
          <h2 className="font-bold mb-2">AI Suggestion</h2>
          <p>Category: {ticket.ai_suggestion.category}</p>
          <p>Priority: {ticket.ai_suggestion.priority}</p>
          <p className="mt-2 whitespace-pre-wrap">{ticket.ai_suggestion.reply_text}</p>
        </div>
      )}

      {ticket.agent_response && (
        <div className="mt-4 p-4 bg-green-50 rounded">
          <h2 className="font-bold mb-2">Agent Response ({ticket.agent_response.action})</h2>
          <p className="whitespace-pre-wrap">{ticket.agent_response.response_text}</p>
        </div>
      )}

      {isAgent && !ticket.agent_response && (
        <div className="mt-6 p-4 border rounded">
          <h2 className="font-bold mb-2">Submit Response</h2>
          {error && <p className="text-red-500 mb-2">{error}</p>}

          <div className="mb-3">
            <button onClick={() => { setAction('accepted'); if (ticket.ai_suggestion) setResponseText(ticket.ai_suggestion.reply_text); }}
              className={`p-2 mr-2 rounded ${action === 'accepted' ? 'bg-blue-500 text-white' : 'bg-gray-200'}`}>
              Accept
            </button>
            <button onClick={() => { setAction('edited'); if (ticket.ai_suggestion) setResponseText(ticket.ai_suggestion.reply_text); }}
              className={`p-2 mr-2 rounded ${action === 'edited' ? 'bg-blue-500 text-white' : 'bg-gray-200'}`}>
              Edit
            </button>
            <button onClick={() => { setAction('overridden'); setResponseText(''); }}
              className={`p-2 rounded ${action === 'overridden' ? 'bg-blue-500 text-white' : 'bg-gray-200'}`}>
              Override
            </button>
          </div>

          <select value={cat} onChange={(e) => setCat(e.target.value)} className="p-2 mb-3 border rounded mr-2">
            <option value="bug">Bug</option>
            <option value="billing">Billing</option>
            <option value="technical">Technical</option>
            <option value="general">General</option>
          </select>

          <select value={pri} onChange={(e) => setPri(e.target.value)} className="p-2 mb-3 border rounded">
            <option value="low">Low</option>
            <option value="medium">Medium</option>
            <option value="high">High</option>
            <option value="urgent">Urgent</option>
          </select>

          <textarea value={responseText} onChange={(e) => setResponseText(e.target.value)}
            className="w-full p-2 border rounded h-32 mb-3" required
          />

          <button onClick={handleResponse} className="p-2 bg-green-500 text-white rounded">
            Submit Response
          </button>
        </div>
      )}

      {isAgent && (
        <div className="mt-4">
          <h2 className="font-bold mb-2">Update Status</h2>
          {ticket.status === 'open' && (
            <button onClick={() => handleStatusChange('in_progress')}
              className="p-2 bg-yellow-500 text-white rounded">
              Mark In Progress
            </button>
          )}
          {ticket.status === 'in_progress' && (
            <button onClick={() => handleStatusChange('resolved')}
              className="p-2 bg-green-500 text-white rounded">
              Mark Resolved
            </button>
          )}
          {ticket.status === 'resolved' && user?.role === 'admin' && (
            <button onClick={() => handleStatusChange('open')}
              className="p-2 bg-red-500 text-white rounded">
              Reopen
            </button>
          )}
        </div>
      )}
    </div>
  );
}
