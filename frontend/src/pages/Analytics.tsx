import { useState, useEffect } from 'react';
import { BarChart, Bar, XAxis, YAxis, Tooltip, PieChart, Pie, Cell, LineChart, Line, ResponsiveContainer } from 'recharts';
import apiClient from '../api/client';

interface AnalyticsData {
  by_category: Record<string, number>;
  by_status: Record<string, number>;
  by_priority: Record<string, number>;
  average_resolution_hours: number;
  daily_counts: { date: string; count: number }[];
  ai_acceptance_rate: number;
}

const COLORS = ['#3b82f6', '#ef4444', '#10b981', '#f59e0b', '#8b5cf6'];

export default function Analytics() {
  const [data, setData] = useState<AnalyticsData | null>(null);
  const [startDate, setStartDate] = useState('');
  const [endDate, setEndDate] = useState('');

  const fetchAnalytics = (sd?: string, ed?: string) => {
    const params = new URLSearchParams();
    if (sd) params.set('start_date', sd);
    if (ed) params.set('end_date', ed);
    apiClient.get(`/analytics/?${params}`).then(({ data }) => setData(data)).catch(() => {});
  };

  useEffect(() => { fetchAnalytics(); }, []);

  const applyFilter = () => { fetchAnalytics(startDate, endDate); };

  if (!data) return <div className="p-6">Loading analytics...</div>;

  const catData = Object.entries(data.by_category).map(([k, v]) => ({ name: k, value: v }));
  const statusData = Object.entries(data.by_status).map(([k, v]) => ({ name: k, value: v }));
  const priorityData = Object.entries(data.by_priority).map(([k, v]) => ({ name: k, value: v }));

  return (
    <div className="max-w-6xl mx-auto mt-10 p-6">
      <h1 className="text-2xl font-bold mb-4">Analytics Dashboard</h1>

      <div className="mb-4 flex gap-2">
        <input type="date" value={startDate} onChange={(e) => setStartDate(e.target.value)}
          className="p-2 border rounded"
        />
        <input type="date" value={endDate} onChange={(e) => setEndDate(e.target.value)}
          className="p-2 border rounded"
        />
        <button onClick={applyFilter} className="p-2 bg-blue-500 text-white rounded">
          Apply Filter
        </button>
      </div>

      <div className="grid grid-cols-3 gap-4 mb-6">
        <div className="p-4 bg-white rounded shadow">
          <h3 className="font-bold">Avg Resolution</h3>
          <p className="text-2xl">{data.average_resolution_hours}h</p>
        </div>
        <div className="p-4 bg-white rounded shadow">
          <h3 className="font-bold">AI Acceptance Rate</h3>
          <p className="text-2xl">{data.ai_acceptance_rate}%</p>
        </div>
      </div>

      <div className="grid grid-cols-2 gap-4 mb-6">
        <div className="p-4 bg-white rounded shadow">
          <h3 className="font-bold mb-2">By Category</h3>
          <ResponsiveContainer width="100%" height={200}>
            <PieChart>
              <Pie data={catData} dataKey="value" nameKey="name" cx="50%" cy="50%" outerRadius={60}>
                {catData.map((_, i) => <Cell key={i} fill={COLORS[i % COLORS.length]} />)}
              </Pie>
              <Tooltip />
            </PieChart>
          </ResponsiveContainer>
        </div>

        <div className="p-4 bg-white rounded shadow">
          <h3 className="font-bold mb-2">By Status</h3>
          <ResponsiveContainer width="100%" height={200}>
            <BarChart data={statusData}>
              <XAxis dataKey="name" />
              <YAxis />
              <Tooltip />
              <Bar dataKey="value" fill="#3b82f6" />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>

      <div className="p-4 bg-white rounded shadow mb-6">
        <h3 className="font-bold mb-2">By Priority</h3>
        <ResponsiveContainer width="100%" height={200}>
          <BarChart data={priorityData}>
            <XAxis dataKey="name" />
            <YAxis />
            <Tooltip />
            <Bar dataKey="value" fill="#f59e0b" />
          </BarChart>
        </ResponsiveContainer>
      </div>

      {data.daily_counts.length > 0 && (
        <div className="p-4 bg-white rounded shadow">
          <h3 className="font-bold mb-2">Daily Ticket Volume (30 days)</h3>
          <ResponsiveContainer width="100%" height={200}>
            <LineChart data={data.daily_counts}>
              <XAxis dataKey="date" />
              <YAxis />
              <Tooltip />
              <Line type="monotone" dataKey="count" stroke="#3b82f6" />
            </LineChart>
          </ResponsiveContainer>
        </div>
      )}
    </div>
  );
}
