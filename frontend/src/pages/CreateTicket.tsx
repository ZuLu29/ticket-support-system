import { useState, type FormEvent } from 'react';
import { useNavigate } from 'react-router-dom';
import apiClient from '../api/client';

export default function CreateTicket() {
  const [subject, setSubject] = useState('');
  const [description, setDescription] = useState('');
  const [error, setError] = useState('');
  const [ticketId, setTicketId] = useState('');
  const navigate = useNavigate();

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError('');
    try {
      const { data } = await apiClient.post('/tickets/', { subject, description });
      setTicketId(data.id);
      setTimeout(() => navigate(`/tickets/${data.id}`), 2000);
    } catch (err: any) {
      const detail = err.response?.data;
      if (detail) {
        const msgs = Object.entries(detail).map(([k, v]) => `${k}: ${v}`).join('; ');
        setError(msgs);
      } else {
        setError('Failed to create ticket');
      }
    }
  };

  if (ticketId) {
    return (
      <div className="max-w-2xl mx-auto mt-10 p-6 bg-white rounded shadow">
        <p className="text-green-500">Ticket created! ID: {ticketId}</p>
        <p>Redirecting to ticket detail...</p>
      </div>
    );
  }

  return (
    <div className="max-w-2xl mx-auto mt-10 p-6 bg-white rounded shadow">
      <h1 className="text-2xl font-bold mb-4">Create Ticket</h1>
      {error && <p className="text-red-500 mb-2">{error}</p>}
      <form onSubmit={handleSubmit}>
        <input type="text" placeholder="Subject (max 255 chars)" value={subject}
          onChange={(e) => setSubject(e.target.value)}
          className="w-full p-2 mb-3 border rounded" required maxLength={255}
        />
        <textarea placeholder="Description (max 5000 chars)" value={description}
          onChange={(e) => setDescription(e.target.value)}
          className="w-full p-2 mb-3 border rounded h-32" required maxLength={5000}
        />
        <button type="submit" className="p-2 bg-blue-500 text-white rounded">
          Submit Ticket
        </button>
        <button type="button" onClick={() => navigate('/tickets')}
          className="p-2 ml-2 bg-gray-300 rounded">
          Cancel
        </button>
      </form>
    </div>
  );
}
