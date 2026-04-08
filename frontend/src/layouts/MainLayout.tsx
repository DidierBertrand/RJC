import { Outlet } from 'react-router-dom';
import Sidebar from '../components/Sidebar';

export default function MainLayout() {
  return (
    <div className="flex h-screen w-full overflow-hidden bg-slate-900 text-white">
      {/* Sidebar Navigation */}
      <Sidebar />
      
      {/* Main Content Area */}
      <main className="flex-1 overflow-y-auto relative">
        <div className="absolute inset-0 bg-white/5 backdrop-blur-3xl -z-10 pointer-events-none" />
        <div className="h-full w-full">
          <Outlet />
        </div>
      </main>
    </div>
  );
}
