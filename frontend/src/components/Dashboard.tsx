import { useState } from 'react';
import { motion } from 'framer-motion';
import { dashboardConfig, type TileData } from '../Config';
import Tile from './Tile';

const containerVariants = {
  hidden: { opacity: 0 },
  visible: {
    opacity: 1,
    transition: {
      staggerChildren: 0.1,
      delayChildren: 0.2
    }
  }
};

export default function Dashboard() {
  const [tiles, setTiles] = useState<TileData[]>(dashboardConfig);
  const [filter, setFilter] = useState('');

  const filteredTiles = tiles.filter(tile => 
    tile.title.toLowerCase().includes(filter.toLowerCase())
  );

  return (
    <div className="min-h-screen relative p-8">
      {/* Background glass effect element */}
      <div className="absolute inset-0 bg-white/5 backdrop-blur-3xl -z-10 pointer-events-none" />

      <header className="mb-12">
        <motion.h1 
          initial={{ opacity: 0, y: -20 }}
          animate={{ opacity: 1, y: 0 }}
          className="text-4xl font-light tracking-wide text-white mb-2"
        >
          Bienvenue.
        </motion.h1>
        <motion.p 
          initial={{ opacity: 0, y: -20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.1 }}
          className="text-gray-400 text-lg"
        >
          Votre espace de travail dynamique.
        </motion.p>
        
        <motion.div
          initial={{ opacity: 0, x: -20 }}
          animate={{ opacity: 1, x: 0 }}
          transition={{ delay: 0.2 }}
          className="mt-6 max-w-sm"
        >
          <input
            type="text"
            placeholder="Rechercher une application..."
            value={filter}
            onChange={(e) => setFilter(e.target.value)}
            className="w-full px-4 py-2 bg-white/10 border border-white/20 rounded-md text-white placeholder-gray-400 focus:outline-none focus:ring-2 focus:ring-blue-500/50 backdrop-blur-sm transition-all"
          />
        </motion.div>
      </header>

      <motion.div
        variants={containerVariants}
        initial="hidden"
        animate="visible"
        className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 xl:grid-cols-6 grid-auto-rows-metro auto-rows-[150px] gap-4"
      >
        {filteredTiles.map((tile) => (
          <Tile key={tile.id} data={tile} />
        ))}
        {filteredTiles.length === 0 && (
          <div className="col-span-full py-12 text-center text-gray-500">
            Aucun résultat trouvé pour "{filter}"
          </div>
        )}
      </motion.div>
    </div>
  );
}
