import { useState, useEffect } from 'react';
import { motion } from 'framer-motion';
import { Scissors, Play, AlertCircle, FileText, CheckCircle2, Loader2, Download, Search, Cloud } from 'lucide-react';
import { cn } from '../lib/utils';

type SplitProgress = {
  total: number;
  current: number;
  percentage: number;
  status: 'idle' | 'running' | 'paused' | 'completed' | 'error';
  lastEmployee: string;
  errors: string[];
};

export default function SplittingPage() {
  const [file, setFile] = useState<File | null>(null);
  const [jobId, setJobId] = useState<string | null>(null);
  const [progress, setProgress] = useState<SplitProgress>({
    total: 0,
    current: 0,
    percentage: 0,
    status: 'idle',
    lastEmployee: '',
    errors: [],
  });

  const [logs, setLogs] = useState<string[]>([]);
  const [searchQuery, setSearchQuery] = useState('');

  const handleStartSplitting = async () => {
    if (!file) return;

    try {
        setLogs(prev => ["Téléchargement du fichier et démarrage du traitement...", ...prev]);
        setProgress(prev => ({ ...prev, status: 'running' }));

        const formData = new FormData();
        formData.append('file', file);

        const response = await fetch('http://localhost:8000/process', {
            method: 'POST',
            body: formData,
        });

        if (!response.ok) throw new Error("Erreur de lancement");
        
        const data = await response.json();
        setJobId(data.job_id);
    } catch (error) {
        setProgress(prev => ({ ...prev, status: 'error' }));
        setLogs(prev => [`Erreur: ${error instanceof Error ? error.message : 'Échec du lancement'}`, ...prev]);
    }
  };

  useEffect(() => {
    let interval: any;

    if (jobId && progress.status === 'running') {
        interval = setInterval(async () => {
            try {
                const response = await fetch(`http://localhost:8000/process/status/${jobId}`);
                if (!response.ok) return;
                
                const data = await response.json();
                
                setProgress({
                    total: data.total,
                    current: data.current,
                    percentage: data.percentage,
                    status: data.status,
                    lastEmployee: data.message,
                    errors: data.error ? [data.error] : [],
                });

                if (data.status === 'completed') {
                    setLogs(prev => ["Terminé : Tous les bulletins ont été découpés et renommés.", ...prev]);
                    clearInterval(interval);
                    // Keep jobId for sync but update local status
                } else if (data.status === 'error') {
                    setLogs(prev => [`Erreur Critique: ${data.error}`, ...prev]);
                    clearInterval(interval);
                    setJobId(null);
                } else {
                    // Update logs based on current progress if new
                    if (data.message && !logs.includes(data.message)) {
                        setLogs(prev => [data.message, ...prev]);
                    }
                }
            } catch (error) {
                console.error("Polling error", error);
            }
        }, 1000);
    }

    return () => clearInterval(interval);
  }, [jobId, progress.status]);

  const handleSyncDropbox = async () => {
    if (!jobId) return;

    try {
        setLogs(prev => ["Démarrage du téléversement vers Dropbox...", ...prev]);
        setProgress(prev => ({ ...prev, status: 'running' })); // Reuse running state for sync

        const response = await fetch(`http://localhost:8000/process/upload/${jobId}`, {
            method: 'POST'
        });

        if (response.ok) {
            setLogs(prev => ["Synchronisation Dropbox en cours en arrière-plan...", ...prev]);
        }
    } catch (error) {
        console.error("Sync error", error);
        alert("Erreur de synchronisation Dropbox");
    }
  };

  return (
    <div className="p-8 h-full flex flex-col max-w-[1600px] mx-auto overflow-hidden">
      <header className="mb-8 flex justify-between items-end shrink-0">
        <div>
          <motion.h1 
            initial={{ opacity: 0, x: -20 }}
            animate={{ opacity: 1, x: 0 }}
            className="text-3xl font-light tracking-wide text-white flex items-center gap-3"
          >
            <Scissors className="w-8 h-8 text-rose-400" />
            Découpage des Bulletins (Splitting)
          </motion.h1>
          <motion.p 
            initial={{ opacity: 0, x: -20 }}
            animate={{ opacity: 1, x: 0 }}
            transition={{ delay: 0.1 }}
            className="text-slate-400 mt-2 text-lg"
          >
            Séparez le PDF principal en fichiers individuels nommés selon le calibrage.
          </motion.p>
        </div>
        
        <div className="flex gap-4">
          <div className="flex flex-col gap-2">
            <input 
              type="file" 
              accept=".pdf" 
              onChange={(e) => setFile(e.target.files?.[0] || null)}
              className="text-xs text-slate-500 file:mr-4 file:py-2 file:px-4 file:rounded-full file:border-0 file:text-xs file:font-semibold file:bg-white/5 file:text-slate-300 hover:file:bg-white/10"
            />
          </div>
          
          {progress.status === 'completed' && (
             <button 
                onClick={handleSyncDropbox}
                className="flex items-center gap-2 bg-emerald-600 hover:bg-emerald-500 text-white px-8 py-4 rounded-xl font-bold shadow-lg shadow-emerald-900/20 transition-all"
             >
                <Cloud className="w-5 h-5" />
                Synchroniser avec Dropbox
             </button>
          )}

          <button 
                onClick={handleStartSplitting}
                disabled={progress.status === 'running' || !file}
                className={cn(
                    "flex items-center gap-2 px-8 py-4 rounded-xl font-bold transition-all shadow-lg",
                    (progress.status === 'running' || !file)
                        ? "bg-slate-700 text-slate-400 cursor-not-allowed" 
                        : "bg-rose-600 hover:bg-rose-500 text-white shadow-rose-900/20"
                )}
            >
                {progress.status === 'running' ? <Loader2 className="w-5 h-5 animate-spin" /> : <Play className="w-5 h-5 fill-current" />}
                Lancer le Traitement
            </button>
        </div>
      </header>

      <div className="flex-1 flex gap-6 overflow-hidden">
        {/* Left Column: Progress & Stats */}
        <div className="w-1/3 flex flex-col gap-6">
            {/* Status Card */}
            <motion.div 
                className="bg-white/5 border border-white/10 rounded-2xl p-6 backdrop-blur-md"
                initial={{ opacity: 0, scale: 0.95 }}
                animate={{ opacity: 1, scale: 1 }}
            >
                <div className="flex justify-between items-center mb-6">
                    <h3 className="text-slate-400 uppercase tracking-widest text-xs font-bold">Progression Globale</h3>
                    <span className={cn(
                        "px-3 py-1 rounded-full text-[10px] uppercase font-bold",
                        progress.status === 'completed' ? "bg-green-500/20 text-green-400" : 
                        progress.status === 'running' ? "bg-blue-500/20 text-blue-400" : "bg-slate-500/20 text-slate-400"
                    )}>
                        {progress.status}
                    </span>
                </div>

                <div className="relative h-4 bg-black/40 rounded-full overflow-hidden mb-4">
                    <motion.div 
                        initial={{ width: 0 }}
                        animate={{ width: `${progress.percentage}%` }}
                        className="absolute inset-y-0 left-0 bg-gradient-to-r from-rose-500 to-rose-400 shadow-[0_0_15px_rgba(244,63,94,0.5)]"
                    />
                </div>

                <div className="flex justify-between text-2xl font-light">
                    <span className="text-white">{progress.percentage}%</span>
                    <span className="text-slate-500">{progress.current} / {progress.total}</span>
                </div>

                {progress.lastEmployee && (
                    <div className="mt-6 pt-6 border-t border-white/5">
                        <p className="text-xs text-slate-500 mb-1">Détails :</p>
                        <p className="text-sm text-rose-300 font-medium truncate">{progress.lastEmployee}</p>
                    </div>
                )}
            </motion.div>

            {/* Output Folder Card */}
            <div className="bg-white/5 border border-white/10 rounded-2xl p-6 backdrop-blur-md">
                <h3 className="text-slate-400 uppercase tracking-widest text-xs font-bold mb-4">Dossier de Sortie</h3>
                <div className="p-4 bg-black/40 rounded-xl border border-white/5 font-mono text-[10px] text-slate-400 break-all">
                    output\RJC\Mois\Etablissement\Bulletin Paie\
                </div>
                <p className="mt-3 text-xs text-slate-500 leading-relaxed italic">
                    Les fichiers seront nommés : <br/>
                    <span className="text-rose-400/70">Structure_matricule_nom_mois_annee.pdf</span>
                </p>
            </div>

            {/* Config Check Card */}
            <div className="bg-white/5 border border-white/10 rounded-2xl p-6 backdrop-blur-md flex-1 overflow-y-auto">
                <h3 className="text-slate-400 uppercase tracking-widest text-xs font-bold mb-4">Auto-Diagnostic</h3>
                <div className="space-y-4">
                    <div className="flex items-center gap-3 text-sm">
                        <CheckCircle2 className="w-4 h-4 text-green-400" />
                        <span className="text-slate-300">Variables OCR calibrées</span>
                    </div>
                    <div className="flex items-center gap-3 text-sm">
                        <CheckCircle2 className="w-4 h-4 text-green-400" />
                        <span className="text-slate-300">Base de données connectée</span>
                    </div>
                    <div className="flex items-center gap-3 text-sm">
                        <div className="w-4 h-4 rounded-full border border-rose-500/20 bg-rose-500/10 flex items-center justify-center">
                            <AlertCircle className="w-3 h-3 text-rose-400" />
                        </div>
                        <span className="text-slate-400">Dropbox : Vérifiez la connexion</span>
                    </div>
                </div>
            </div>
        </div>

        {/* Right Column: Active Logs & List */}
        <div className="flex-1 bg-black/20 border border-white/10 rounded-2xl flex flex-col overflow-hidden">
            <div className="p-4 border-b border-white/5 bg-white/5 flex gap-4 items-center">
                <div className="relative flex-1">
                    <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-500" />
                    <input 
                        type="text" 
                        placeholder="Rechercher un log ou matricule..." 
                        className="w-full bg-black/40 border border-white/10 rounded-xl py-2 pl-10 pr-4 text-sm focus:outline-none focus:border-rose-500/50 transition-colors"
                        value={searchQuery}
                        onChange={(e) => setSearchQuery(e.target.value)}
                    />
                </div>
                {progress.status === 'completed' && (
                    <button className="flex items-center gap-2 px-4 py-2 bg-white/5 hover:bg-white/10 border border-white/10 rounded-xl text-xs text-white transition-all">
                        <Download className="w-4 h-4" />
                        Journal Complet
                    </button>
                )}
            </div>

            <div className="flex-1 overflow-y-auto p-4 space-y-2">
                {logs.length === 0 ? (
                    <div className="h-full flex flex-col items-center justify-center text-slate-600">
                        <FileText className="w-12 h-12 mb-4 opacity-10" />
                        <p className="text-sm italic">En attente d'un fichier PDF pour commencer...</p>
                    </div>
                ) : (
                    logs
                    .filter(log => log.toLowerCase().includes(searchQuery.toLowerCase()))
                    .map((log, i) => (
                        <motion.div 
                            initial={{ opacity: 0, x: 10 }}
                            animate={{ opacity: 1, x: 0 }}
                            key={i}
                            className={cn(
                                "p-3 rounded-lg text-xs font-mono border",
                                log.toLowerCase().includes('terminé') || log.toLowerCase().includes('succès') ? "bg-green-500/10 border-green-500/20 text-green-300 shadow-[0_0_10px_rgba(34,197,94,0.1)]" :
                                log.toLowerCase().includes('erreur') ? "bg-red-500/10 border-red-500/20 text-red-300" :
                                "bg-white/5 border-white/10 text-slate-400"
                            )}
                        >
                            <span className="opacity-50 mr-2">[{new Date().toLocaleTimeString()}]</span>
                            {log}
                        </motion.div>
                    ))
                )}
            </div>
        </div>
      </div>
    </div>
  );
}
