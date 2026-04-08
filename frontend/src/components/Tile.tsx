import { motion } from 'framer-motion';
import type { TileData } from '../Config';
import { cn } from '../lib/utils';

interface TileProps {
  data: TileData;
}

const spanClasses = {
  small: 'col-span-1 row-span-1',
  wide: 'col-span-2 row-span-1',
  large: 'col-span-2 row-span-2',
};

export const itemVariants = {
  hidden: { opacity: 0, scale: 0.8 },
  visible: { 
    opacity: 1, 
    scale: 1,
    transition: { type: 'spring' as const, stiffness: 200, damping: 20 }
  }
};

import { useNavigate } from 'react-router-dom';

export default function Tile({ data }: TileProps) {
  const Icon = data.icon;
  const navigate = useNavigate();
  
  return (
    <motion.div
      onClick={() => data.route && navigate(data.route)}
      variants={itemVariants}
      whileHover={{ scale: 1.05, y: -5, boxShadow: "0px 10px 30px rgba(0,0,0,0.3)" }}
      whileTap={{ scale: 0.95 }}
      className={cn(
        "cursor-pointer text-white flex flex-col justify-between p-4 shadow-lg backdrop-blur-md bg-opacity-90 border border-white/10 hover:border-white/30 transition-colors duration-300",
        data.color,
        spanClasses[data.span]
      )}
    >
      <div className="flex w-full justify-between items-start">
        <Icon className={cn("text-white opacity-80", data.span === 'large' ? 'w-12 h-12' : 'w-8 h-8')} />
        {data.content && data.span !== 'small' && (
          <span className="text-sm font-medium opacity-80 bg-black/20 px-2 py-1 rounded">
            {data.content}
          </span>
        )}
      </div>
      
      <div className="mt-4">
        <h3 className={cn("font-semibold truncate", data.span === 'large' ? 'text-2xl' : 'text-lg')}>
          {data.title}
        </h3>
      </div>
    </motion.div>
  );
}
