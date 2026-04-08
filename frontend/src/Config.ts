import { 
  Sliders, 
  Scissors, 
  Cloud, 
  MessageCircle, 
  PieChart, 
  Settings 
} from 'lucide-react';

export type TileData = {
  id: string;
  title: string;
  icon: any; 
  color: string;
  span: 'small' | 'wide' | 'large'; // small: 1x1, wide: 2x1, large: 2x2
  content?: string;
  route?: string; // Ajout d'une route pour la navigation future
};

export const dashboardConfig: TileData[] = [
  {
    id: 'calibrage',
    title: 'Calibrage',
    icon: Sliders,
    color: 'bg-indigo-600',
    span: 'wide',
    content: 'Paramétrage des données sources',
    route: '/calibrage'
  },
  {
    id: 'splitting',
    title: 'Splitting',
    icon: Scissors,
    color: 'bg-orange-500',
    span: 'large',
    content: 'Découpage & Renommage des bulletins',
    route: '/splitting'
  },
  {
    id: 'cloud',
    title: 'Sauvegarde Cloud',
    icon: Cloud,
    color: 'bg-blue-600',
    span: 'wide',
    content: 'Dropbox, QrCode & Filigrane',
    route: '/cloud'
  },
  {
    id: 'whatsapp',
    title: 'Envoi WhatsApp',
    icon: MessageCircle,
    color: 'bg-green-500',
    span: 'large',
    content: 'Distribution via WAHA API',
    route: '/whatsapp'
  },
  {
    id: 'statistiques',
    title: 'Statistiques & KPIs',
    icon: PieChart,
    color: 'bg-purple-600',
    span: 'wide',
    content: 'Suivi de la distribution',
    route: '/statistiques'
  },
  {
    id: 'parametres',
    title: 'Paramètres',
    icon: Settings,
    color: 'bg-gray-700',
    span: 'small',
    content: 'Clés API & Accès',
    route: '/parametres'
  }
];
