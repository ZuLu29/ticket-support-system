import { useState, useEffect } from 'react';
import { Link } from 'react-router-dom';
import apiClient from '../api/client';

interface Ticket {
  id: string;
  subject: string;
  status: string;
  priority: string | null;
  created_at: string;
}

export default function TicketList() {
  const [tickets, setTickets] = useState<Ticket[]>([]);
  useEffect(() => {
    apiClient.get('/tickets/').then(({ data }) => setTickets(data)).catch(() => {});
  }, []);

  const statusColors: Record<string, string> = {
    open: 'bg-yellow-100 text-yellow-800',
    in_progress: 'bg-blue-100 text-blue-800',
    resolved: 'bg-green-100 text-green-800',
  };

  return (
    <div className="max-w-4xl mx-auto mt-10 p-6">
      <div className="flex justify-between items-center mb-4">
        <h1 className="text-2xl font-bold">Tickets</h1>
        <Link to="/tickets/new"
          className="p-2 bg-blue-500 text-white rounded">
          New Ticket
        </Link>
      </div>
      {tickets.length === 0 ? (
        <p className="text-gray-500">No tickets yet.</p>
      ) : (
        <table className="w-full border-collapse">
          <thead>
            <tr className="bg-gray-100">
              <th className="p-2 text-left">Subject</th>
              <th className="p-2 text-left">Status</th>
              <th className="p-2 text-left">Priority</th>
              <th className="p-2 text-left">Created</th>
            </tr>
          </thead>
          <tbody>
            {tickets.map((t) => (
              <tr key={t.id} className="border-t hover:bg-gray-50">
                <td className="p-2">
                  <Link to={`/tickets/${t.id}`} className="text-blue-500">
                    {t.subject}
                  </Link>
                </td>
                <td className="p-2">
                  <span className={`px-2 py-1 rounded text-sm ${statusColors[t.status] || ''}`}>
                    {t.status}
                  </span>
                </td>
                <td className="p-2">{t.priority || '-'}</td>
                <td className="p-2">{new Date(t.created_at).toLocaleDateString()}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}
