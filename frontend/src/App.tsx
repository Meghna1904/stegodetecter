import { BrowserRouter, Routes, Route } from 'react-router-dom';
import Layout from './components/Layout';
import Dashboard from './pages/Dashboard';
import Home from './pages/Home';
import Embed from './pages/Embed';
import Extract from './pages/Extract';
import About from './pages/About';
import Explain from './pages/Explain';

function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<Layout />}>
          <Route index element={<Dashboard />} />
          <Route path="analyze" element={<Home />} />
          <Route path="embed" element={<Embed />} />
          <Route path="extract" element={<Extract />} />
          <Route path="explain" element={<Explain />} />
          <Route path="about" element={<About />} />
        </Route>
      </Routes>
    </BrowserRouter>
  );
}

export default App;
