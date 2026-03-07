import React from 'react';
import { Outlet, NavLink } from 'react-router-dom';

const Layout: React.FC = () => {
    return (
        <>
            {/* Background Animated Blobs */}
            <div className="bg-blobs">
                <div className="blob blob-1"></div>
                <div className="blob blob-2"></div>
            </div>

            {/* Navigation Bar */}
            <header>
                <nav className="navbar">
                    <NavLink to="/" className="nav-title" style={{ textDecoration: 'none' }}>
                        <i className="fa-solid fa-shield-halved"></i>
                        StegoGuard
                    </NavLink>
                    <div className="nav-links">
                        <NavLink to="/" end className={({ isActive }) => isActive ? "active" : ""}>Home</NavLink>
                        <NavLink to="/analyze" className={({ isActive }) => isActive ? "active" : ""}>Analyze</NavLink>
                        <NavLink to="/embed" className={({ isActive }) => isActive ? "active" : ""}>Embed</NavLink>
                        <NavLink to="/extract" className={({ isActive }) => isActive ? "active" : ""}>Extract</NavLink>
                        <NavLink to="/explain" className={({ isActive }) => isActive ? "active" : ""} style={{ color: '#ffbd2e' }}>⚡ XAI</NavLink>
                        <NavLink to="/about" className={({ isActive }) => isActive ? "active" : ""}>About</NavLink>
                    </div>
                </nav>
            </header>

            {/* Main Content Area */}
            <main className="main-content">
                <div className="container">
                    <Outlet />
                </div>
            </main>
        </>
    );
};

export default Layout;
