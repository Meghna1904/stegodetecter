import React, { useState, useEffect } from 'react';
import axios from 'axios';

interface ExplainResult {
    verdict: string;
    confidence: number;
    method: string;
    heatmap?: string;   // base64 PNG – image only
    chart?: string;     // base64 PNG – audio / pdf
    findings: string[];
}

const ConfidenceRing: React.FC<{ pct: number; verdict: string }> = ({ pct, verdict }) => {
    const [animated, setAnimated] = useState(0);
    useEffect(() => {
        const t = setTimeout(() => setAnimated(pct), 100);
        return () => clearTimeout(t);
    }, [pct]);

    const v_up = verdict.toUpperCase();
    const isStego = v_up === 'STEGO' || v_up === 'MALICIOUS';
    const isSusp = v_up === 'SUSPICIOUS';
    const color = isStego ? '#ff3366' : isSusp ? '#ffbd2e' : '#00e1ff';
    const r = 52;
    const circ = 2 * Math.PI * r;
    const dash = (animated / 100) * circ;

    return (
        <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: '10px' }}>
            <svg width="140" height="140" viewBox="0 0 120 120">
                <circle cx="60" cy="60" r={r} fill="none" stroke="rgba(255,255,255,0.06)" strokeWidth="10" />
                <circle
                    cx="60" cy="60" r={r}
                    fill="none"
                    stroke={color}
                    strokeWidth="10"
                    strokeDasharray={`${dash} ${circ}`}
                    strokeDashoffset="0"
                    strokeLinecap="round"
                    transform="rotate(-90 60 60)"
                    style={{ transition: 'stroke-dasharray 1.2s cubic-bezier(0.16,1,0.3,1)', filter: `drop-shadow(0 0 8px ${color})` }}
                />
                <text x="60" y="57" textAnchor="middle" fill={color} fontFamily="'Outfit',sans-serif" fontWeight="800" fontSize="22">{pct}%</text>
                <text x="60" y="72" textAnchor="middle" fill="#a0aec0" fontFamily="'Inter',sans-serif" fontSize="10">Confidence</text>
            </svg>
            <div style={{
                padding: '7px 20px', borderRadius: '30px', fontWeight: 800,
                fontSize: '15px', letterSpacing: '1.5px',
                background: isStego ? 'rgba(255,51,102,0.12)' : isSusp ? 'rgba(255,189,46,0.12)' : 'rgba(0,225,255,0.12)',
                border: `1px solid ${color}`,
                color,
                boxShadow: `0 0 20px ${isStego ? 'rgba(255,51,102,0.3)' : isSusp ? 'rgba(255,189,46,0.3)' : 'rgba(0,225,255,0.3)'}`,
            }}>
                {isStego ? '⚠️ STEGOMALWARE' : isSusp ? '⚠️ SUSPICIOUS' : '✅ CLEAN'}
            </div>
        </div>
    );
};

const Explain: React.FC = () => {
    const [fileType, setFileType] = useState('image');
    const [file, setFile] = useState<File | null>(null);
    const [loading, setLoading] = useState(false);
    const [isDragOver, setIsDragOver] = useState(false);
    const [result, setResult] = useState<ExplainResult | null>(null);
    const [error, setError] = useState<string | null>(null);

    const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
        if (e.target.files?.length) {
            setFile(e.target.files[0]);
            setResult(null);
            setError(null);
        }
    };

    const handleDrop = (e: React.DragEvent<HTMLDivElement>) => {
        e.preventDefault();
        setIsDragOver(false);
        if (e.dataTransfer.files?.length) {
            setFile(e.dataTransfer.files[0]);
            setResult(null);
            setError(null);
        }
    };

    const handleSubmit = async (e: React.FormEvent) => {
        e.preventDefault();
        if (!file) return;
        setLoading(true);
        setResult(null);
        setError(null);

        const form = new FormData();
        form.append('file', file);

        try {
            const res = await axios.post(`/api/explain/${fileType}`, form);
            setResult(res.data);
        } catch (err: unknown) {
            const msg = (err as { response?: { data?: { error?: string } } })?.response?.data?.error || String(err);
            setError(msg);
        } finally {
            setLoading(false);
        }
    };

    const accept = fileType === 'image' ? 'image/*' : fileType === 'audio' ? '.wav' : fileType === 'docx' ? '.docx' : '.pdf';
    const icon = fileType === 'image' ? 'fa-file-image' : fileType === 'audio' ? 'fa-file-audio' : fileType === 'docx' ? 'fa-file-word' : 'fa-file-pdf';
    const methodLabel = fileType === 'image' ? 'Grad-CAM' : fileType === 'audio' ? 'LIME' : 'SHAP';

    return (
        <div className="card" style={{ maxWidth: '760px', margin: '0 auto' }}>
            {/* Header */}
            <div className="card-header">
                <div style={{
                    display: 'inline-flex', alignItems: 'center', gap: '10px',
                    padding: '8px 18px', borderRadius: '40px',
                    background: 'rgba(255,189,46,0.1)', border: '1px solid rgba(255,189,46,0.25)',
                    marginBottom: '18px',
                }}>
                    <i className="fa-solid fa-brain" style={{ color: '#ffbd2e' }}></i>
                    <span style={{ color: '#ffbd2e', fontWeight: 700, fontSize: '12px', letterSpacing: '1px' }}>
                        EXPLAINABLE AI
                    </span>
                </div>
                <h1 style={{ fontSize: '28px', marginBottom: '10px' }}>XAI Forensic Analysis</h1>
                <p style={{ color: 'var(--text-muted)' }}>
                    Upload a file to receive a <strong>confidence score, visual heatmap</strong>, and plain-English explanations
                    using <strong>{methodLabel}</strong> for <span style={{ color: 'var(--primary-color)' }}>{fileType}</span> files.
                </p>
            </div>

            <form onSubmit={handleSubmit}>
                {/* File Type */}
                <div className="form-group">
                    <label htmlFor="fileType"><i className="fa-solid fa-file"></i> File Type</label>
                    <select id="fileType" value={fileType} onChange={e => { setFileType(e.target.value); setFile(null); setResult(null); }}>
                        <option value="image">🖼️  Image — Grad-CAM Heatmap</option>
                        <option value="audio">🎵  Audio (.wav) — LIME Feature Analysis</option>
                        <option value="pdf">📄  PDF — SHAP Feature Importance</option>
                        <option value="docx">📝  DOCX (Word) — SHAP Feature Importance</option>
                    </select>
                </div>

                {/* Drop Zone */}
                <div
                    className={`form-group file-drop-area ${isDragOver ? 'dragover' : ''}`}
                    onDragOver={e => { e.preventDefault(); setIsDragOver(true); }}
                    onDragLeave={() => setIsDragOver(false)}
                    onDrop={handleDrop}
                >
                    <i className={`fa-solid ${file ? icon : 'fa-upload'}`}></i>
                    {file ? (
                        <p className="file-msg">Selected: <span>{file.name}</span></p>
                    ) : (
                        <p className="file-msg">Drag & Drop a {fileType} here or <span>Browse files</span></p>
                    )}
                    <input type="file" className="file-input" accept={accept} onChange={handleFileChange} required />
                </div>

                <button type="submit" className="btn" disabled={loading || !file} style={{
                    background: 'linear-gradient(90deg, #ffbd2e, #ff8c00)',
                    boxShadow: '0 8px 25px rgba(255,189,46,0.4)',
                    color: '#000',
                }}>
                    {loading
                        ? <><i className="fa-solid fa-circle-notch fa-spin"></i> Running {methodLabel} Analysis...</>
                        : <><i className="fa-solid fa-brain"></i> Explain Prediction</>}
                </button>
            </form>

            {/* Loading State */}
            {loading && (
                <div className="loader-wrapper">
                    <div className="spinner" style={{ borderLeftColor: '#ffbd2e' }}></div>
                    <div className="loader-text" style={{ color: '#ffbd2e' }}>
                        {fileType === 'image' ? 'Computing Grad-CAM activation maps...'
                            : fileType === 'audio' ? 'Running LIME tabular explanation...'
                                : fileType === 'docx' ? 'Computing SHAP structural feature values...'
                                    : 'Computing SHAP TreeExplainer values...'}
                    </div>
                </div>
            )}

            {/* Error */}
            {error && !loading && (
                <div style={{
                    marginTop: '20px', padding: '16px', borderRadius: '12px',
                    background: 'rgba(255,51,102,0.1)', border: '1px solid rgba(255,51,102,0.3)',
                    color: 'var(--danger-color)', fontSize: '14px',
                }}>
                    <i className="fa-solid fa-circle-exclamation" style={{ marginRight: '8px' }}></i> {error}
                </div>
            )}

            {/* Result */}
            {result && !loading && (
                <div style={{ marginTop: '36px', animation: 'fadeUp 0.5s ease' }}>

                    {/* Top row: confidence ring + method badge */}
                    <div style={{ display: 'flex', gap: '24px', alignItems: 'flex-start', marginBottom: '30px', flexWrap: 'wrap' }}>
                        <ConfidenceRing pct={result.confidence} verdict={result.verdict} />

                        <div style={{ flex: 1, minWidth: '240px' }}>
                            <div style={{
                                display: 'inline-flex', gap: '8px', alignItems: 'center',
                                padding: '6px 14px', borderRadius: '20px',
                                background: 'rgba(255,189,46,0.1)', border: '1px solid rgba(255,189,46,0.25)',
                                marginBottom: '14px',
                            }}>
                                <i className="fa-solid fa-flask" style={{ color: '#ffbd2e', fontSize: '12px' }}></i>
                                <span style={{ color: '#ffbd2e', fontWeight: 700, fontSize: '12px' }}>Method: {result.method}</span>
                            </div>

                            <div className="terminal-window">
                                <div className="terminal-header">
                                    <div className="terminal-dot dot-red"></div>
                                    <div className="terminal-dot dot-yellow"></div>
                                    <div className="terminal-dot dot-green"></div>
                                    <span style={{ marginLeft: 'auto', fontSize: '11px', color: 'rgba(255,255,255,0.4)', fontFamily: 'monospace' }}>
                                        findings
                                    </span>
                                </div>
                                <div className="terminal-body" style={{ fontSize: '13px', lineHeight: 1.8 }}>
                                    {result.findings.map((f: string, i: number) => (
                                        <div key={i} style={{
                                            minHeight: f === '' ? '10px' : 'auto',
                                            fontWeight: f.startsWith('━') || f.startsWith('🚨') || f.startsWith('⚠️') || f.startsWith('✅') ? 700 : 400,
                                            color: f.startsWith('🚨') ? '#ff3366'
                                                : f.startsWith('⚠️') ? '#ffbd2e'
                                                    : f.startsWith('✅') ? '#00e1ff'
                                                        : f.startsWith('🔴') ? '#ff6b6b'
                                                            : f.startsWith('🟢') ? '#4ecdc4'
                                                                : 'inherit',
                                        }}>{f}</div>
                                    ))}
                                </div>
                            </div>
                        </div>
                    </div>

                    {/* Heatmap (image Grad-CAM) */}
                    {result.heatmap && (
                        <div>
                            <div style={{
                                display: 'flex', alignItems: 'center', gap: '8px',
                                marginBottom: '12px',
                            }}>
                                <i className="fa-solid fa-fire-flame-curved" style={{ color: '#ff6b35' }}></i>
                                <h3 style={{ margin: 0, fontSize: '16px', fontWeight: 700 }}>Grad-CAM Activation Heatmap</h3>
                            </div>
                            <div style={{ position: 'relative', borderRadius: '14px', overflow: 'hidden', border: '1px solid rgba(255,255,255,0.1)' }}>
                                <img
                                    src={`data:image/png;base64,${result.heatmap}`}
                                    alt="Grad-CAM Heatmap"
                                    style={{ width: '100%', display: 'block' }}
                                />
                                <div style={{
                                    position: 'absolute', bottom: '10px', left: '10px',
                                    background: 'rgba(0,0,0,0.7)', borderRadius: '8px',
                                    padding: '5px 12px', fontSize: '12px', color: '#fff', fontWeight: 600,
                                }}>
                                    🔴 Red = suspicious regions &nbsp;|&nbsp; 🔵 Blue = normal regions
                                </div>
                            </div>
                        </div>
                    )}

                    {/* Chart (SHAP / LIME) */}
                    {result.chart && (
                        <div>
                            <div style={{ display: 'flex', alignItems: 'center', gap: '8px', marginBottom: '12px' }}>
                                <i className="fa-solid fa-chart-bar" style={{ color: 'var(--primary-color)' }}></i>
                                <h3 style={{ margin: 0, fontSize: '16px', fontWeight: 700 }}>
                                    {result.method} Feature Importance Chart
                                </h3>
                            </div>
                            <div style={{ borderRadius: '14px', overflow: 'hidden', border: '1px solid rgba(255,255,255,0.1)' }}>
                                <img
                                    src={`data:image/png;base64,${result.chart}`}
                                    alt={`${result.method} chart`}
                                    style={{ width: '100%', display: 'block' }}
                                />
                            </div>
                            <div style={{ marginTop: '10px', fontSize: '13px', color: 'var(--text-muted)', textAlign: 'center' }}>
                                🔴 Red bars push prediction → <strong>STEGO</strong> &nbsp;|&nbsp; 🔵 Blue bars push prediction → <strong>CLEAN</strong>
                            </div>
                        </div>
                    )}
                </div>
            )}
        </div>
    );
};

export default Explain;
