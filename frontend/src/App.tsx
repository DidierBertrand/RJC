import { BrowserRouter as Router, Routes, Route } from 'react-router-dom';
import MainLayout from './layouts/MainLayout';
import Dashboard from './components/Dashboard';
import CalibragePage from './pages/CalibragePage';
import SplittingPage from './pages/SplittingPage';

function App() {
  return (
    <Router>
      <div className="App selection:bg-blue-500/30">
        <Routes>
          <Route path="/" element={<MainLayout />}>
            <Route index element={<Dashboard />} />
            <Route path="calibrage" element={<CalibragePage />} />
            <Route path="splitting" element={<SplittingPage />} />
            {/* Placeholder routes matching the dashboard config */}
            <Route path="cloud" element={<div className="p-8 text-white">Module Sauvegarde Cloud (En cours...)</div>} />
            <Route path="whatsapp" element={<div className="p-8 text-white">Module Envoi WhatsApp (En cours...)</div>} />
            <Route path="statistiques" element={<div className="p-8 text-white">Module Statistiques (En cours...)</div>} />
            <Route path="parametres" element={<div className="p-8 text-white">Module Paramètres (En cours...)</div>} />
          </Route>
        </Routes>
      </div>
    </Router>
  );
}

export default App;
