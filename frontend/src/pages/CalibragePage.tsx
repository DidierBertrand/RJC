import { useState, useRef, useEffect, type MouseEvent } from 'react';
import { motion } from 'framer-motion';
import { FileText, Save, CheckCircle2, Crosshair, Upload, Loader2, RefreshCw, Play } from 'lucide-react';
import { cn } from '../lib/utils';

type Variable = {
  id: string;
  name: string;
  color: string;
  borderColor: string;
  mapped: boolean;
};

type Coords = {
  x1: number;
  y1: number;
  x2: number;
  y2: number;
};

const initialVariables: Variable[] = [
  { id: 'matricule', name: 'Matricule', color: 'bg-blue-500', borderColor: 'border-blue-400', mapped: false },
  { id: 'nom', name: 'Nom Complet', color: 'bg-green-500', borderColor: 'border-green-400', mapped: false },
  { id: 'departement', name: 'Département', color: 'bg-orange-500', borderColor: 'border-orange-400', mapped: false },
  { id: 'date', name: 'Date (Mois/Année)', color: 'bg-purple-500', borderColor: 'border-purple-400', mapped: false },
  { id: 'etablissement', name: 'Établissement', color: 'bg-pink-500', borderColor: 'border-pink-400', mapped: false },
];

export default function CalibragePage() {
  const [variables, setVariables] = useState<Variable[]>(initialVariables);
  const [activeVar, setActiveVar] = useState<string | null>('matricule');
  const [specimenImage, setSpecimenImage] = useState<string | null>(null);
  const [specimenFile, setSpecimenFile] = useState<File | null>(null);
  const [isUploading, setIsUploading] = useState(false);
  const [isTesting, setIsTesting] = useState(false);
  const [testResults, setTestResults] = useState<{fields: any, filename: string} | null>(null);
  const [allCoords, setAllCoords] = useState<Record<string, Coords>>({});
  const [currentSelection, setCurrentSelection] = useState<Coords | null>(null);
  const [isDrawing, setIsDrawing] = useState(false);
  
  const canvasRef = useRef<HTMLDivElement>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);

  // Load existing config on mount
  useEffect(() => {
    fetch('http://localhost:8000/config')
      .then(res => res.json())
      .then(data => {
        if (data && Object.keys(data).length > 0) {
          setAllCoords(data);
          setVariables(prev => prev.map(v => ({
            ...v,
            mapped: !!data[v.id]
          })));
        }
      })
      .catch(err => console.error("Could not load config", err));
  }, []);

  const handleFileUpload = async (event: React.ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    if (!file) return;

    setSpecimenFile(file);
    setIsUploading(true);
    const formData = new FormData();
    formData.append('file', file);

    try {
      const response = await fetch('http://localhost:8000/render-specimen', {
        method: 'POST',
        body: formData,
      });
      const data = await response.json();
      setSpecimenImage(data.image);
    } catch (error) {
      console.error("Error uploading file", error);
      alert("Erreur lors du rendu du PDF");
    } finally {
      setIsUploading(false);
    }
  };

  const startDrawing = (e: MouseEvent) => {
    if (!activeVar || !canvasRef.current || !specimenImage) return;
    
    const rect = canvasRef.current.getBoundingClientRect();
    const x = e.clientX - rect.left + canvasRef.current.scrollLeft;
    const y = e.clientY - rect.top + canvasRef.current.scrollTop;
    
    setIsDrawing(true);
    setCurrentSelection({ x1: x, y1: y, x2: x, y2: y });
  };

  const draw = (e: MouseEvent) => {
    if (!isDrawing || !currentSelection || !canvasRef.current) return;
    
    const rect = canvasRef.current.getBoundingClientRect();
    setCurrentSelection({
      ...currentSelection,
      x2: e.clientX - rect.left + canvasRef.current.scrollLeft,
      y2: e.clientY - rect.top + canvasRef.current.scrollTop
    });
  };

  const endDrawing = () => {
    if (!isDrawing || !currentSelection || !activeVar) return;
    
    // Normalize coordinates (ensure x1,y1 is top-left)
    const normalized = {
      x1: Math.min(currentSelection.x1, currentSelection.x2),
      y1: Math.min(currentSelection.y1, currentSelection.y2),
      x2: Math.max(currentSelection.x1, currentSelection.x2),
      y2: Math.max(currentSelection.y1, currentSelection.y2),
    };

    setAllCoords(prev => ({
      ...prev,
      [activeVar]: normalized
    }));
    
    setVariables(prev => prev.map(v => v.id === activeVar ? { ...v, mapped: true } : v));
    setIsDrawing(false);
    setCurrentSelection(null);
  };

  const saveConfig = async () => {
    try {
      const response = await fetch('http://localhost:8000/config/save', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(allCoords),
      });
      if (response.ok) {
        alert("Configuration sauvegardée avec succès !");
      }
    } catch (error) {
      console.error("Error saving config", error);
      alert("Erreur lors de la sauvegarde");
    }
  };

  const handleTestCalibration = async () => {
    if (!specimenFile) {
        alert("Veuillez d'abord charger un spécimen");
        return;
    }

    setIsTesting(true);
    setTestResults(null);

    const formData = new FormData();
    formData.append('file', specimenFile);
    formData.append('coords', JSON.stringify(allCoords));

    try {
        const response = await fetch('http://localhost:8000/extract-test', {
            method: 'POST',
            body: formData,
        });
        const data = await response.json();
        setTestResults(data);
    } catch (error) {
        console.error("Test error", error);
        alert("Erreur lors du test d'extraction");
    } finally {
        setIsTesting(false);
    }
  };

  return (
    <div className="p-8 h-full flex flex-col max-w-[1600px] mx-auto">
      <header className="mb-8 flex justify-between items-end shrink-0">
        <div>
          <motion.h1 
            initial={{ opacity: 0, x: -20 }}
            animate={{ opacity: 1, x: 0 }}
            className="text-3xl font-light tracking-wide text-white flex items-center gap-3"
          >
            <Crosshair className="w-8 h-8 text-indigo-400" />
            Calibrage OCR & Coordonnées
          </motion.h1>
          <motion.p 
            initial={{ opacity: 0, x: -20 }}
            animate={{ opacity: 1, x: 0 }}
            transition={{ delay: 0.1 }}
            className="text-slate-400 mt-2 text-lg"
          >
            Chargez un PDF, sélectionnez une variable et délimitez la zone d'extraction.
          </motion.p>
        </div>
        
        <div className="flex gap-4">
          <input 
            type="file" 
            ref={fileInputRef} 
            className="hidden" 
            accept=".pdf" 
            onChange={handleFileUpload} 
          />
          <button 
            onClick={() => fileInputRef.current?.click()}
            className="flex items-center gap-2 bg-white/10 hover:bg-white/20 text-white px-6 py-3 rounded-lg font-medium transition-colors"
          >
            {isUploading ? <Loader2 className="w-5 h-5 animate-spin" /> : <Upload className="w-5 h-5" />}
            Charger un Spécimen
          </button>
          
           <button 
            onClick={handleTestCalibration}
            disabled={isTesting || !specimenFile}
            className={cn(
                "flex items-center gap-2 px-6 py-3 rounded-lg font-medium transition-colors",
                isTesting || !specimenFile ? "bg-slate-700 text-slate-500 cursor-not-allowed" : "bg-emerald-600 hover:bg-emerald-500 text-white shadow-lg shadow-emerald-900/20"
            )}
          >
            {isTesting ? <Loader2 className="w-5 h-5 animate-spin" /> : <Play className="w-5 h-5 fill-current" />}
            Tester l'Extraction
          </button>

          <button 
            onClick={saveConfig}
            className="flex items-center gap-2 bg-indigo-600 hover:bg-indigo-500 text-white px-6 py-3 rounded-lg shadow-lg font-medium transition-colors"
          >
            <Save className="w-5 h-5" />
            Sauvegarder JSON
          </button>
        </div>
      </header>

      <div className="flex-1 flex gap-6 overflow-hidden">
        
        {/* Left Panel: Variables Selection */}
        <motion.div 
          className="w-1/4 flex flex-col gap-4 bg-white/5 border border-white/10 rounded-2xl p-5 backdrop-blur-md overflow-y-auto"
        >
          <h2 className="text-xl font-medium mb-2">Variables</h2>
          
          <div className="space-y-2">
            {variables.map((v) => (
              <div 
                key={v.id}
                onClick={() => setActiveVar(v.id)}
                className={cn(
                  "p-3 rounded-xl cursor-pointer border transition-all flex justify-between items-center group",
                  activeVar === v.id 
                    ? "bg-indigo-500/20 border-indigo-500 shadow-[0_0_10px_rgba(99,102,241,0.2)]" 
                    : "bg-black/20 border-white/5 hover:border-white/10"
                )}
              >
                <div className="flex items-center gap-3">
                  <div className={cn("w-2.5 h-2.5 rounded-full", v.color)} />
                  <span className={cn("text-sm font-medium", activeVar === v.id ? "text-white" : "text-slate-400")}>
                    {v.name}
                  </span>
                </div>
                {v.mapped ? (
                  <CheckCircle2 className="w-4 h-4 text-green-400" />
                ) : (
                  <div className="w-4 h-4 rounded-full border border-white/10" />
                )}
              </div>
            ))}
          </div>

          {activeVar && (
            <div className="mt-6 p-4 bg-indigo-500/10 border border-indigo-500/20 rounded-xl">
               <p className="text-xs text-indigo-300 uppercase tracking-wider font-bold mb-1">Mode Actif</p>
               <p className="text-sm text-white">Dessinez la zone pour : <strong>{variables.find(v => v.id === activeVar)?.name}</strong></p>
            </div>
          )}
        </motion.div>

        {/* Center Panel: Interactive Viewer */}
        <motion.div 
          className="flex-1 bg-white/5 border border-white/10 rounded-2xl p-4 backdrop-blur-md flex flex-col relative overflow-hidden"
        >
          {!specimenImage ? (
            <div className="flex-1 flex flex-col items-center justify-center text-slate-500 border-2 border-dashed border-white/10 rounded-xl">
               <FileText className="w-16 h-16 mb-4 opacity-20" />
               <p>Veuillez charger un fichier PDF pour commencer le calibrage</p>
            </div>
          ) : (
            <div 
              ref={canvasRef}
              className="flex-1 relative overflow-auto bg-slate-800 rounded-lg cursor-crosshair select-none"
              onMouseDown={startDrawing}
              onMouseMove={draw}
              onMouseUp={endDrawing}
              onMouseLeave={endDrawing}
            >
              <div className="relative inline-block">
                <img 
                  src={specimenImage} 
                  alt="Specimen" 
                  className="max-w-none origin-top-left"
                  draggable={false}
                />
                
                {/* Existing boxes */}
                {Object.entries(allCoords).map(([key, coords]) => {
                  const varInfo = variables.find(v => v.id === key);
                  if (!varInfo) return null;
                  
                   return (
                    <div 
                      key={key}
                      className={cn(
                        "absolute border-2 pointer-events-none group z-30 flex items-center justify-center",
                        varInfo.borderColor
                      )}
                      style={{
                        left: coords.x1,
                        top: coords.y1,
                        width: Math.abs(coords.x2 - coords.x1),
                        height: Math.abs(coords.y2 - coords.y1),
                        backgroundColor: `${varInfo.color.includes('blue') ? 'rgba(59, 130, 246, 0.15)' : 
                                          varInfo.color.includes('green') ? 'rgba(34, 197, 94, 0.15)' : 
                                          varInfo.color.includes('orange') ? 'rgba(249, 115, 22, 0.15)' : 
                                          varInfo.color.includes('purple') ? 'rgba(168, 85, 247, 0.15)' : 
                                          'rgba(236, 72, 153, 0.15)'}`,
                        boxShadow: '0 0 10px rgba(0,0,0,0.2)',
                        boxSizing: 'border-box'
                      }}
                    >
                      <span className={cn(
                        "absolute -top-6 left-0 text-[10px] px-2 py-0.5 rounded-t text-white font-bold whitespace-nowrap z-40 shadow-lg",
                        varInfo.color
                      )}>
                        {varInfo.name}
                      </span>
                    </div>
                  );
                })}

                {/* Current temporary selection */}
                 {isDrawing && currentSelection && (
                  <div 
                    className="absolute border-2 border-dashed border-yellow-400 bg-yellow-400/20 pointer-events-none z-50 ring-2 ring-black/20"
                    style={{
                      left: Math.min(currentSelection.x1, currentSelection.x2),
                      top: Math.min(currentSelection.y1, currentSelection.y2),
                      width: Math.abs(currentSelection.x2 - currentSelection.x1),
                      height: Math.abs(currentSelection.y2 - currentSelection.y1),
                      boxSizing: 'border-box'
                    }}
                  />
                )}
              </div>
            </div>
          )}
        </motion.div>

        {/* Right Panel: JSON Preview */}
         <motion.div 
          className="w-1/4 flex flex-col gap-6"
        >
          {/* Test Results Section */}
          <div className="bg-emerald-500/10 border border-emerald-500/20 rounded-2xl p-5 backdrop-blur-md">
            <h3 className="text-emerald-400 uppercase tracking-widest text-[10px] font-bold mb-4 flex items-center gap-2">
                <Play className="w-3 h-3 fill-current" />
                Résultat Simulation
            </h3>
            
            {!testResults ? (
                <p className="text-slate-500 text-xs italic">Cliquez sur "Tester" pour voir l'OCR</p>
            ) : (
                <div className="space-y-4">
                    <div className="space-y-1">
                        <p className="text-[10px] text-slate-500 uppercase">Fichier simulé :</p>
                        <p className="text-sm font-mono text-emerald-300 break-all bg-black/40 p-2 rounded border border-emerald-500/10">
                            {testResults.filename}
                        </p>
                    </div>
                    
                    <div className="space-y-2">
                        {Object.entries(testResults.fields).map(([key, val]) => (
                            <div key={key} className="flex justify-between text-[11px] border-b border-white/5 pb-1">
                                <span className="text-slate-500 capitalize">{key} :</span>
                                <span className="text-white font-medium">{val as string}</span>
                            </div>
                        ))}
                    </div>
                </div>
            )}
          </div>

          {/* JSON Explorer */}
          <div className="bg-black/40 border border-white/10 rounded-2xl p-5 backdrop-blur-md font-mono text-xs flex-1 overflow-y-auto">
            <div className="flex justify-between items-center mb-4">
                <h2 className="text-[10px] font-bold tracking-wider uppercase text-slate-400">coordinates.json</h2>
                <RefreshCw onClick={() => setAllCoords({})} className="w-3 h-3 text-slate-500 cursor-pointer hover:text-white transition-colors" />
            </div>
            <pre className="text-indigo-300 overflow-x-auto">
                {JSON.stringify(allCoords, null, 2)}
            </pre>
          </div>
        </motion.div>

      </div>
    </div>
  );
}
