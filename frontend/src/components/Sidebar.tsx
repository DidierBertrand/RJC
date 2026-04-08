import { NavLink } from 'react-router-dom';
import { Home, LogOut } from 'lucide-react';
import { dashboardConfig } from '../Config';
import { cn } from '../lib/utils';
import { motion } from 'framer-motion';

export default function Sidebar() {
  return (
    <motion.div 
      initial={{ x: -100, opacity: 0 }}
      animate={{ x: 0, opacity: 1 }}
      className="h-screen w-20 flex flex-col items-center py-6 bg-slate-900/50 backdrop-blur-xl border-r border-white/10 shrink-0"
    >
      <NavLink 
        to="/"
        className={({ isActive }) => cn(
          "p-3 rounded-xl mb-8 transition-colors text-gray-300 hover:bg-white/10 hover:text-white",
          isActive && "bg-white/20 text-white shadow-[0_0_15px_rgba(255,255,255,0.2)]"
        )}
        title="Tableau de bord"
      >
        <Home className="w-6 h-6" />
      </NavLink>

      <div className="flex-1 w-full space-y-4 flex flex-col items-center">
        {dashboardConfig.map((item) => {
          const Icon = item.icon;
          return (
            <NavLink
              key={item.id}
              to={item.route || "/"}
              className={({ isActive }) => cn(
                "p-3 rounded-xl transition-all relative group flex justify-center w-3/4 text-gray-400 hover:text-white",
                isActive ? "bg-white/10 text-white" : "hover:bg-white/5"
              )}
              title={item.title}
            >
              <Icon className={cn("w-6 h-6", item.color.replace('bg-', 'text-').replace('500', '400').replace('600', '400'))} />
              
              {/* Tooltip */}
              <div className="absolute left-full ml-3 px-3 py-1 bg-slate-800 text-white text-sm rounded-md opacity-0 group-hover:opacity-100 pointer-events-none transition-opacity flex items-center whitespace-nowrap z-50">
                {item.title}
                <div className="absolute right-full top-1/2 -mt-1 w-0 h-0 border-r-[4px] border-r-slate-800 border-y-[4px] border-y-transparent"></div>
              </div>
            </NavLink>
          );
        })}
      </div>

      <button className="p-3 mt-auto rounded-xl transition-colors text-gray-400 hover:bg-red-500/20 hover:text-red-400" title="Déconnexion">
        <LogOut className="w-6 h-6" />
      </button>
    </motion.div>
  );
}
