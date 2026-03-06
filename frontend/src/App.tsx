import React from 'react';
import { BrowserRouter, Routes, Route } from 'react-router-dom';
import Layout from './components/Layout';
import Home from './pages/Home';
import Embed from './pages/Embed';
import Extract from './pages/Extract';

function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<Layout />}>
          <Route index element={<Home />} />
          <Route path="embed" element={<Embed />} />
          <Route path="extract" element={<Extract />} />
        </Route>
      </Routes>
    </BrowserRouter>
  );
}

export default App;
