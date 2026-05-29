import { BrowserRouter, Routes, Route, Navigate, Link } from 'react-router-dom';
import { AuthProvider, useAuth } from './context/AuthContext';
import Login from './pages/Login';
import Register from './pages/Register';
import CreateTicket from './pages/CreateTicket';
import TicketList from './pages/TicketList';
import TicketDetail from './pages/TicketDetail';
import Analytics from './pages/Analytics';

function NavBar() {
  const { user, logout } = useAuth();

  return (
    <nav className="bg-gray-800 text-white p-4 flex justify-between items-center">
      <div className="flex gap-4">
        <Link to="/tickets" className="hover:text-gray-300">Tickets</Link>
        {user?.role === 'admin' && <Link to="/analytics" className="hover:text-gray-300">Analytics</Link>}
      </div>
      <div className="flex gap-4 items-center">
        <span>{user?.email} ({user?.role})</span>
        <button onClick={logout} className="bg-red-500 px-3 py-1 rounded">Logout</button>
      </div>
    </nav>
  );
}

function ProtectedRoute({ children }: { children: React.ReactNode }) {
  const { user, loading } = useAuth();
  if (loading) return <div className="p-6">Loading...</div>;
  if (!user) return <Navigate to="/login" />;
  return <>{children}</>;
}

function AppRoutes() {
  const { user, loading } = useAuth();

  if (loading) return <div className="p-6">Loading...</div>;

  return (
    <Routes>
      <Route path="/login" element={user ? <Navigate to="/tickets" /> : <Login />} />
      <Route path="/register" element={user ? <Navigate to="/tickets" /> : <Register />} />
      <Route path="/tickets" element={<ProtectedRoute><TicketList /></ProtectedRoute>} />
      <Route path="/tickets/new" element={<ProtectedRoute><CreateTicket /></ProtectedRoute>} />
      <Route path="/tickets/:id" element={<ProtectedRoute><TicketDetail /></ProtectedRoute>} />
      <Route path="/analytics" element={
        <ProtectedRoute>
          {user?.role === 'admin' ? <Analytics /> : <Navigate to="/tickets" />}
        </ProtectedRoute>
      } />
      <Route path="*" element={<Navigate to="/tickets" />} />
    </Routes>
  );
}

function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <AppInner />
      </AuthProvider>
    </BrowserRouter>
  );
}

function AppInner() {
  const { user, loading } = useAuth();

  return (
    <div className="min-h-screen bg-gray-100">
      {!loading && user && <NavBar />}
      <AppRoutes />
    </div>
  );
}

export default App;
