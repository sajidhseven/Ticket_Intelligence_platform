import {
    BrowserRouter,
    Routes,
    Route,
    Navigate
} from "react-router-dom";

import Dashboard from "./pages/Dashboard";
import AdminDashboard from "./pages/AdminDashboard";
import { useEffect, useState } from "react";
import { getMe, authErrorMessage } from "./services/api";
import Incidents from "./pages/Incidents";
import TicketDetails from "./pages/TicketDetails";
import Login from "./pages/Login";
import Register from "./pages/Register";


function ProtectedRoute({ children, roles }) {
    const token = localStorage.getItem("access_token");
    const [session, setSession] = useState(null);
    const [error, setError] = useState("");
    useEffect(() => {
        let active = true;
        if (token) getMe().then(user => {
            if (!active) return;
            localStorage.setItem("username", user.username);
            localStorage.setItem("role", user.role);
            setSession(user);
        }).catch(e => { if (active) setError(authErrorMessage(e)); });
        return () => { active = false; };
    }, [token]);
    if (!token) return <Navigate to="/login" replace />;
    if (error) return <div className="login-page"><div className="login-card"><h2>Session unavailable</h2><p>{error}</p><button className="primary-button" onClick={() => window.location.reload()}>Retry</button> <button className="primary-button" onClick={() => {localStorage.removeItem("access_token");localStorage.removeItem("username");localStorage.removeItem("role");window.location.href="/login";}}>Return to login</button></div></div>;
    if (!session) return <div className="page-loading">Checking your session…</div>;
    if (roles && !roles.includes(session.role)) return <Navigate to="/" replace />;
    return children;
}

function App() {

    return (

        <BrowserRouter>

            <Routes>

                {/* PUBLIC ROUTES */}

                <Route
                    path="/login"
                    element={<Login />}
                />

                <Route
                    path="/register"
                    element={<Register />}
                />


                {/* PROTECTED ROUTES */}

                <Route
                    path="/"
                    element={
                        <ProtectedRoute>
                            <Dashboard />
                        </ProtectedRoute>
                    }
                />

                <Route
                    path="/tickets/:ticketId"
                    element={
                        <ProtectedRoute>
                            <TicketDetails />
                        </ProtectedRoute>
                    }
                />


                <Route path="/incidents" element={<ProtectedRoute roles={["admin", "support_agent"]}><Incidents /></ProtectedRoute>} />
                <Route path="/admin" element={<ProtectedRoute roles={["admin"]}><AdminDashboard /></ProtectedRoute>} />

                {/* FALLBACK */}

                <Route
                    path="*"
                    element={
                        <Navigate
                            to="/"
                            replace
                        />
                    }
                />

            </Routes>

        </BrowserRouter>
    );
}


export default App;